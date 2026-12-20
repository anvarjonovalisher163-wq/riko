"""Riko's agent loop: one user turn -> model -> tools -> model ... -> answer.

The loop runs on the Messages API (we host it), because every chat user
gets their own dialog and the tools act on our own database and Telegram.
History is stored append-only (exact API payloads, thinking blocks
included) and replayed whole on the next turn.

Events yielded to the caller (the SSE endpoint or the Telegram bot):
  {"type": "text", "delta": str}
  {"type": "tool", "name": str, "status": "start" | "done" | "error", "label": str}
  {"type": "attachment", "kind": "image" | "video" | "site", "url": str, "title": str}
  {"type": "ping"}
  {"type": "error", "message": str}
  {"type": "done", "dialog_id": int}
"""
import asyncio
import json
import logging
from typing import Any, AsyncIterator, Literal

import anthropic
import openai
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from .. import billing
from ..config import get_settings, load_prompt
from ..features import NOT_READY, SOON, features
from ..models import Dialog, Generation, Message, Project, Reminder, User, utcnow
from ..services import imagegen, reminders, sites, videogen
from . import claude, free
from .registry import ChatModel, get_model

log = logging.getLogger(__name__)
MAX_STEPS = 8


# ---------------------------------------------------------------- tool inputs

class SetReminder(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    first_run_local: str
    repeat: Literal["none", "hourly", "daily", "weekly", "interval"] = "none"
    interval_minutes: int | None = None
    mode: Literal["text", "agent"] = "text"


class CancelReminder(BaseModel):
    reminder_id: int


class GenerateImage(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    aspect: Literal["square", "portrait", "landscape"] = "square"


class GenerateVideo(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)


class BuildSite(BaseModel):
    kind: Literal["site", "presentation"] = "site"
    title: str = Field(min_length=1, max_length=200)
    brief: str = Field(min_length=10, max_length=8000)


class EditSite(BaseModel):
    project_id: int
    change: str = Field(min_length=3, max_length=4000)


class Empty(BaseModel):
    pass


def _schema(model: type[BaseModel]) -> dict:
    s = model.model_json_schema()
    s.pop("title", None)
    for p in s.get("properties", {}).values():
        p.pop("title", None)
    return s


TOOL_SPECS: list[tuple[str, str, type[BaseModel], str]] = [
    ("set_reminder",
     "Foydalanuvchiga keyinroq Telegram orqali o'zi yozadigan eslatma qo'yadi. "
     "first_run_local — foydalanuvchi mintaqasidagi vaqt, format YYYY-MM-DDTHH:MM. "
     "repeat: none (bir marta), hourly, daily, weekly yoki interval (interval_minutes bilan, kamida 30). "
     "mode=text — matnni o'zini yuboradi (dori ichish, suv ichish). "
     "mode=agent — vaqti kelganda Riko vazifani bajarib natijani yuboradi "
     "(masalan dollar kursi, ob-havo, kunni rejalash); bunda text — bajariladigan vazifa.",
     SetReminder, "Eslatma qo'yilmoqda"),
    ("list_reminders", "Foydalanuvchining faol eslatmalari ro'yxati.", Empty, "Eslatmalar ko'rilmoqda"),
    ("cancel_reminder", "Eslatmani o'chiradi (id list_reminders dan).", CancelReminder,
     "Eslatma o'chirilmoqda"),
    ("generate_image",
     "Matndan rasm yaratadi. prompt — rasmning batafsil tavsifi (ingliz tilida yaxshiroq). "
     f"Narxi {billing.COSTS['image']} kredit.", GenerateImage, "Rasm chizilmoqda"),
    ("generate_video",
     "Matndan 5-6 soniyalik video yaratishni boshlaydi; tayyor bo'lgach Studiyada chiqadi va "
     f"Telegramga yuboriladi. Narxi {billing.COSTS['video']} kredit.", GenerateVideo,
     "Video navbatga qo'yilmoqda"),
    ("build_site",
     "Bir sahifali sayt (kind=site) yoki taqdimot (kind=presentation) yasaydi va havolasini qaytaradi. "
     "brief — maqsad, bo'limlar, matnlar, uslub, kontaktlar: qancha batafsil bo'lsa shuncha yaxshi. "
     f"Narxi {billing.COSTS['site']} kredit, 1-3 daqiqa davom etadi.", BuildSite, "Sayt yasalmoqda"),
    ("edit_site",
     "Avval yasalgan sayt yoki taqdimotga o'zgartirish kiritadi. "
     f"Narxi {billing.COSTS['site_edit']} kredit.", EditSite, "Sayt yangilanmoqda"),
    ("list_projects", "Foydalanuvchining saytlari, taqdimotlari va botlari.", Empty,
     "Loyihalar ko'rilmoqda"),
]
TOOL_LABELS = {name: label for name, _, _, label in TOOL_SPECS}
TOOL_INPUTS = {name: model for name, _, model, _ in TOOL_SPECS}


def anthropic_tools() -> list[dict]:
    tools: list[dict] = [
        {"name": n, "description": d, "input_schema": _schema(m), "eager_input_streaming": True}
        for n, d, m, _ in TOOL_SPECS
    ]
    tools.append(claude.WEB_SEARCH_TOOL)
    return tools


def openai_tools() -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": d, "parameters": _schema(m)}}
            for n, d, m, _ in TOOL_SPECS]


# ---------------------------------------------------------------- tool runtime

class ToolContext:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.attachments: list[dict] = []


class ToolFailure(Exception):
    pass


async def run_tool(ctx: ToolContext, name: str, raw_input: Any) -> str:
    model = TOOL_INPUTS.get(name)
    if model is None:
        raise ToolFailure(f"unknown tool {name}")
    try:
        args = model.model_validate(raw_input if isinstance(raw_input, dict) else {})
    except ValidationError as e:
        raise ToolFailure(f"invalid input: {e.errors(include_url=False)}") from e
    db, user = ctx.db, ctx.user

    if name == "set_reminder":
        try:
            r = reminders.create(db, user, args.text, args.first_run_local, args.repeat,
                                 args.interval_minutes, args.mode)
        except reminders.ReminderError as e:
            raise ToolFailure(str(e)) from e
        return json.dumps({"ok": True, **reminders.describe(r, user)}, ensure_ascii=False)

    if name == "list_reminders":
        rows = db.query(Reminder).filter(Reminder.user_id == user.id, Reminder.active).all()
        return json.dumps([reminders.describe(r, user) for r in rows], ensure_ascii=False)

    if name == "cancel_reminder":
        r = db.get(Reminder, args.reminder_id)
        if not r or r.user_id != user.id:
            raise ToolFailure("Bunday eslatma yo'q")
        r.active = False
        db.commit()
        return '{"ok": true}'

    if name in ("generate_image", "generate_video"):
        kind = "image" if name == "generate_image" else "video"
        if not features()[kind]:
            raise ToolFailure(SOON[kind])
    if name == "generate_image":
        taken = billing.charge(db, user, billing.COSTS["image"], "image")
        try:
            url = await imagegen.generate(args.prompt, args.aspect)
        except imagegen.ImageError as e:
            billing.refund(db, user, taken, "image")
            raise ToolFailure(str(e)) from e
        db.add(Generation(user_id=user.id, kind="image", prompt=args.prompt, status="done", url=url,
                          cost=billing.COSTS["image"], charged_plan=taken[0], charged_extra=taken[1]))
        db.commit()
        billing.mark_quest(db, user, "image")
        ctx.attachments.append({"kind": "image", "url": url, "title": ""})
        return json.dumps({"ok": True, "url": url, "note": "Rasm foydalanuvchiga ko'rsatildi."})

    if name == "generate_video":
        taken = billing.charge(db, user, billing.COSTS["video"], "video")
        try:
            job = await videogen.start(args.prompt)
        except videogen.VideoError as e:
            billing.refund(db, user, taken, "video")
            raise ToolFailure(str(e)) from e
        db.add(Generation(user_id=user.id, kind="video", prompt=args.prompt, provider_job_id=job,
                          cost=billing.COSTS["video"], charged_plan=taken[0], charged_extra=taken[1]))
        db.commit()
        return '{"ok": true, "status": "video tayyorlanmoqda, 1-5 daqiqa"}'

    if name == "build_site":
        taken = billing.charge(db, user, billing.COSTS["site"], "site")
        try:
            html = await sites.build(args.kind, args.title, args.brief)
        except Exception as e:
            billing.refund(db, user, taken, "site")
            raise ToolFailure(str(e) if isinstance(e, sites.SiteError) else "Sayt yasalmadi") from e
        p = Project(user_id=user.id, kind=args.kind, title=args.title, slug=sites.new_slug(),
                    brief=args.brief, html=html)
        db.add(p)
        db.commit()
        billing.mark_quest(db, user, args.kind)
        url = f"{get_settings().public_base_url.rstrip('/')}/s/{p.slug}"
        ctx.attachments.append({"kind": "site", "url": url, "title": args.title})
        return json.dumps({"ok": True, "project_id": p.id, "url": url})

    if name == "edit_site":
        p = db.get(Project, args.project_id)
        if not p or p.user_id != user.id or p.kind not in ("site", "presentation"):
            raise ToolFailure("Bunday sayt yo'q")
        taken = billing.charge(db, user, billing.COSTS["site_edit"], "site_edit")
        try:
            p.html = await sites.edit(p.kind, p.html, args.change)
        except Exception as e:
            billing.refund(db, user, taken, "site_edit")
            raise ToolFailure(str(e) if isinstance(e, sites.SiteError) else "O'zgartirib bo'lmadi") from e
        p.updated_at = utcnow()
        db.commit()
        url = f"{get_settings().public_base_url.rstrip('/')}/s/{p.slug}"
        ctx.attachments.append({"kind": "site", "url": url, "title": p.title})
        return json.dumps({"ok": True, "url": url})

    if name == "list_projects":
        rows = db.query(Project).filter(Project.user_id == user.id).all()
        base = get_settings().public_base_url.rstrip("/")
        return json.dumps([{"id": p.id, "kind": p.kind, "title": p.title,
                            "url": f"https://t.me/{p.bot_username}" if p.kind == "bot" else f"{base}/s/{p.slug}"}
                           for p in rows], ensure_ascii=False)

    raise ToolFailure(f"unhandled tool {name}")


async def _with_heartbeat(coro, interval: float = 10.0) -> AsyncIterator[tuple[str, Any]]:
    """Run `coro`, yielding ("ping", None) every `interval` s, then ("result", value)."""
    task = asyncio.ensure_future(coro)
    while True:
        done, _ = await asyncio.wait({task}, timeout=interval)
        if done:
            yield "result", task.result()
            return
        yield "ping", None


async def _execute(ctx: ToolContext, name: str, raw: Any) -> AsyncIterator[dict]:
    """Run one tool, yielding UI events; the final event carries the result."""
    yield {"type": "tool", "name": name, "status": "start", "label": TOOL_LABELS.get(name, name)}
    try:
        async for kind, value in _with_heartbeat(run_tool(ctx, name, raw)):
            if kind == "ping":
                yield {"type": "ping"}
            else:
                yield {"type": "tool", "name": name, "status": "done", "label": TOOL_LABELS.get(name, name)}
                yield {"type": "_result", "content": value, "is_error": False}
    except billing.InsufficientCredits as e:
        yield {"type": "tool", "name": name, "status": "error", "label": "Kredit yetmaydi"}
        yield {"type": "_result", "content": e.detail["message"] + " Foydalanuvchiga Profil bo'limida "
               "kredit yoki tarif olishni taklif qil.", "is_error": True}
    except ToolFailure as e:
        yield {"type": "tool", "name": name, "status": "error", "label": str(e)[:120]}
        yield {"type": "_result", "content": str(e), "is_error": True}
    except Exception:  # noqa: BLE001 — never break the dialog on a tool bug
        log.exception("tool %s crashed", name)
        yield {"type": "tool", "name": name, "status": "error", "label": "Xatolik"}
        yield {"type": "_result", "content": "Ichki xatolik, keyinroq qayta urinib ko'ring.",
               "is_error": True}


# ---------------------------------------------------------------- history

def _save(db: Session, dialog: Dialog, role: str, payload: dict, provider: str, text: str = "",
          visible: bool = False, attachments: list | None = None) -> Message:
    m = Message(dialog_id=dialog.id, role=role, provider=provider, payload=payload, text=text,
                visible=visible, attachments=attachments or [])
    db.add(m)
    dialog.updated_at = utcnow()
    db.commit()
    return m


def _history(db: Session, dialog: Dialog) -> list[Message]:
    return db.query(Message).filter(Message.dialog_id == dialog.id).order_by(Message.id).all()


def anthropic_history(rows: list[Message]) -> list[dict]:
    out = []
    for m in rows:
        if m.provider == "anthropic" or m.role == "system" or (m.visible and isinstance(m.payload.get("content"), str)):
            out.append(m.payload)
    return out


def openai_history(rows: list[Message], system: str) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": system}]
    for m in rows:
        content = m.payload.get("content")
        if m.provider == "openai" and not m.visible and m.role != "system":
            continue  # tool-call plumbing of an earlier OpenAI turn
        if isinstance(content, str):
            out.append({"role": m.role, "content": content})
        elif m.role == "assistant" and m.text:
            out.append({"role": "assistant", "content": m.text})
    return out


def _time_note(user: User) -> str:
    now = reminders.local_now(user)
    return (f"Hozirgi vaqt foydalanuvchi mintaqasida ({user.timezone}): "
            f"{now:%Y-%m-%d %H:%M}, {now:%A}. Kredit balansi: {billing.balance(user)}.")


# ---------------------------------------------------------------- main entry

async def run_turn(db: Session, user: User, dialog: Dialog, user_text: str) -> AsyncIterator[dict]:
    model = get_model(user.model_key)
    if model.key not in billing.allowed_models(user):
        model = get_model("lite")

    s = get_settings()
    if (model.provider == "anthropic" and not s.anthropic_api_key) or \
            (model.provider == "free" and not free.enabled()) or \
            (model.provider == "openai" and not s.openai_api_key):
        yield {"type": "error", "message": NOT_READY}
        return

    rows = _history(db, dialog)
    if len(rows) >= get_settings().dialog_max_messages:
        yield {"type": "error", "message": "Bu suhbat juda uzun bo'ldi. Yangi suhbat oching."}
        return

    try:
        taken = billing.charge(db, user, billing.COSTS[model.cost_key], f"chat:{model.key}")
    except billing.InsufficientCredits as e:
        yield {"type": "error", "message": e.detail["message"] + " Profil bo'limida to'ldiring."}
        return

    if not rows:
        dialog.title = (user_text.strip().splitlines() or ["Suhbat"])[0][:60]
    tag = "anthropic" if model.provider == "anthropic" else "openai"   # history format
    _save(db, dialog, "user", {"role": "user", "content": user_text}, tag,
          text=user_text, visible=True)
    _save(db, dialog, "system", {"role": "system", "content": _time_note(user)}, tag)

    ctx = ToolContext(db, user)
    produced = False
    first_new_id = _history(db, dialog)[-1].id
    try:
        runner = _run_anthropic if model.provider == "anthropic" else _run_openai
        async for ev in runner(db, dialog, model, ctx):
            if ev["type"] == "text":
                produced = True
            yield ev
    except (anthropic.APIError, openai.APIError) as e:
        log.error("provider error in dialog %s: %s", dialog.id, e)
        if not produced:
            billing.refund(db, user, taken, "chat")
        yield {"type": "error", "message": NOT_READY}
    finally:
        _close_turn(db, dialog, ctx.attachments, first_new_id)
    yield {"type": "done", "dialog_id": dialog.id}


def _close_turn(db: Session, dialog: Dialog, attachments: list[dict], after_id: int) -> None:
    """Leave the history valid for the next turn and pin this turn's media.

    The next request must not start with a user/system entry right after
    another one left open (a refusal, an error, a cut-off tool loop), so
    an unanswered turn gets a short assistant note.
    """
    rows = _history(db, dialog)
    if rows and rows[-1].role != "assistant":
        # plain-string payload: valid for both providers, so tagged "anthropic" to be replayed by both
        _save(db, dialog, "assistant", {"role": "assistant", "content": "(javob yakunlanmadi)"}, "anthropic")
        rows = _history(db, dialog)
    if not attachments:
        return
    new = [m for m in rows if m.id > after_id and m.role == "assistant"]
    if not new or any(m.attachments for m in new):
        return
    target = next((m for m in reversed(new) if m.visible), new[-1])
    target.attachments = attachments
    target.visible = True
    db.commit()


async def _run_anthropic(db: Session, dialog: Dialog, model: ChatModel, ctx: ToolContext) -> AsyncIterator[dict]:
    system = [{"type": "text", "text": load_prompt("system.txt"), "cache_control": {"type": "ephemeral"}}]
    tools = anthropic_tools()
    for _ in range(MAX_STEPS):
        messages = anthropic_history(_history(db, dialog))
        try:
            async with claude.client().beta.messages.stream(
                model=model.model_id,
                max_tokens=get_settings().chat_max_tokens,
                system=system,
                tools=tools,
                messages=messages,
                cache_control={"type": "ephemeral"},
                **claude.extra_params(model.model_id, model.effort),
            ) as stream:
                async for event in stream:
                    if event.type == "content_block_delta" and getattr(event.delta, "type", "") == "text_delta":
                        yield {"type": "text", "delta": event.delta.text}
                    elif event.type == "content_block_start" and getattr(event.content_block, "type", "") == "server_tool_use":
                        yield {"type": "tool", "name": "web_search", "status": "start", "label": "Internetdan qidirilmoqda"}
                final = await stream.get_final_message()
        except ValueError as e:
            # unparseable streamed tool input: nothing usable from this step
            log.warning("bad tool JSON in dialog %s: %s", dialog.id, e)
            yield {"type": "error", "message": "Javobni o'qib bo'lmadi, qayta yozing."}
            return

        if final.stop_reason == "refusal":
            yield {"type": "error", "message": "Bu so'rovga javob bera olmayman."}
            return

        content = [b.model_dump(mode="json", exclude_none=True) for b in final.content]
        text = claude.text_of(final)
        tool_uses = [b for b in final.content if getattr(b, "type", "") == "tool_use"]
        _save(db, dialog, "assistant", {"role": "assistant", "content": content}, "anthropic",
              text=text, visible=bool(text))

        if final.stop_reason == "pause_turn":
            continue  # server tool (web search) needs another round
        if not tool_uses:
            return

        results = []
        for block in tool_uses:
            if final.stop_reason != "tool_use":
                # cut off (max_tokens): never run a truncated call, but keep history valid
                results.append({"type": "tool_result", "tool_use_id": block.id, "is_error": True,
                                "content": "Javob uzilib qoldi, vazifani qisqaroq qilib qayta urin."})
                continue
            before = len(ctx.attachments)
            async for ev in _execute(ctx, block.name, block.input):
                if ev["type"] == "_result":
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": ev["content"], "is_error": ev["is_error"]})
                else:
                    yield ev
            for att in ctx.attachments[before:]:
                yield {"type": "attachment", **att}
        _save(db, dialog, "user", {"role": "user", "content": results}, "anthropic")
        if final.stop_reason != "tool_use":
            return
    yield {"type": "error", "message": "Vazifa juda ko'p qadam talab qildi, uni bo'lib bering."}


def _trim(messages: list[dict], keep: int) -> list[dict]:
    """System prompt + the last `keep` messages, starting at a user message (shorter prompt = faster answer)."""
    head, rest = messages[:1], messages[1:]
    if len(rest) <= keep:
        return messages
    rest = rest[-keep:]
    while rest and rest[0]["role"] != "user":
        rest = rest[1:]
    return head + rest


async def _run_openai(db: Session, dialog: Dialog, model: ChatModel, ctx: ToolContext) -> AsyncIterator[dict]:
    if model.provider == "free":
        client, extra = free.client(), free.speed_params()
    else:
        client, extra = openai.AsyncOpenAI(api_key=get_settings().openai_api_key), {}
    tools = openai_tools()
    keep = get_settings().chat_history_window
    scratch: list[dict] = []   # this turn's tool-call messages
    for _ in range(MAX_STEPS):
        messages = _trim(openai_history(_history(db, dialog), load_prompt("system.txt")), keep) + scratch
        try:
            stream = await client.chat.completions.create(model=model.model_id, messages=messages, tools=tools,
                                                          stream=True, **extra)
        except openai.BadRequestError:
            if not extra:
                raise
            extra = {}   # provider rejected a speed option: retry plain
            stream = await client.chat.completions.create(model=model.model_id, messages=messages, tools=tools,
                                                          stream=True)
        text_parts: list[str] = []
        calls: dict[int, dict] = {}
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content:
                text_parts.append(delta.content)
                yield {"type": "text", "delta": delta.content}
            for tc in delta.tool_calls or []:
                c = calls.setdefault(tc.index if tc.index is not None else len(calls),
                                     {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if tc.id:
                    c["id"] = tc.id
                if tc.function and tc.function.name:
                    c["function"]["name"] += tc.function.name
                if tc.function and tc.function.arguments:
                    c["function"]["arguments"] += tc.function.arguments
        text = "".join(text_parts)
        if not calls:
            _save(db, dialog, "assistant", {"role": "assistant", "content": text}, "openai",
                  text=text, visible=True, attachments=ctx.attachments)
            return
        tool_calls = [calls[i] for i in sorted(calls)]
        for i, c in enumerate(tool_calls):
            c["id"] = c["id"] or f"call_{len(scratch)}_{i}"
        call_msg = {"role": "assistant", "content": text, "tool_calls": tool_calls}
        scratch.append(call_msg)
        _save(db, dialog, "assistant", call_msg, "openai")
        for tc in tool_calls:
            try:
                raw = json.loads(tc["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                raw = None
            before = len(ctx.attachments)
            result = {"role": "tool", "tool_call_id": tc["id"], "content": "invalid JSON"}
            async for ev in _execute(ctx, tc["function"]["name"], raw):
                if ev["type"] == "_result":
                    result["content"] = ev["content"]
                else:
                    yield ev
            for att in ctx.attachments[before:]:
                yield {"type": "attachment", **att}
            scratch.append(result)
            _save(db, dialog, "user", result, "openai")
    yield {"type": "error", "message": "Vazifa juda ko'p qadam talab qildi, uni bo'lib bering."}


async def run_turn_collect(db: Session, user: User, dialog: Dialog, text: str,
                           on_text=None) -> tuple[str, list[dict]]:
    """Collect a turn for Telegram DMs; on_text(text_so_far) is awaited as text streams in."""
    parts, attachments, errors = [], [], []
    async for ev in run_turn(db, user, dialog, text):
        if ev["type"] == "text":
            parts.append(ev["delta"])
            if on_text:
                await on_text("".join(parts))
        elif ev["type"] == "attachment":
            attachments.append(ev)
        elif ev["type"] == "error":
            errors.append(ev["message"])
    return ("".join(parts).strip() or "\n".join(errors)), attachments
