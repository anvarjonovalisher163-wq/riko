"""Main bot webhook: /start, Stars payments, chatting with Riko in DMs, AI-free replies in groups."""
import asyncio
import logging
import random
import time

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from ..config import get_settings
from ..db import SessionLocal
from ..deps import get_or_create_user
from ..features import NOT_READY
from ..llm import agent
from ..models import Dialog
from ..services import group_replies, tg
from .payments import handle_successful_payment, parse_payload

log = logging.getLogger(__name__)
router = APIRouter(tags=["telegram"])

WELCOME = (
    "Salom, {name}! [[hello]] Men Riko — shaxsiy AI yordamchingizman.\n\n"
    "[[checklist]] Eslataman: «ertaga 9:00 da dori ichishni eslat»\n"
    "[[coffee]] Har tong kurs yoki ob-havoni yuboraman\n"
    "[[idea]] Rasm va video yarataman\n"
    "[[coding]] Sayt, taqdimot va Telegram bot yasab beraman\n\n"
    "Shu yerga yozing yoki ilovani oching 👇"
)


def open_app_markup() -> dict:
    return {"inline_keyboard": [[{"text": "Riko'ni ochish",
                                  "web_app": {"url": get_settings().public_base_url}}]]}


@router.post("/tg/{secret}")
async def webhook(secret: str, request: Request, background: BackgroundTasks,
                  x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    s = get_settings()
    if secret != s.webhook_secret or x_telegram_bot_api_secret_token != s.webhook_secret:
        raise HTTPException(403)
    update = await request.json()

    if pcq := update.get("pre_checkout_query"):
        ok = True
        try:
            parse_payload(pcq.get("invoice_payload", ""))
        except ValueError:
            ok = False
        await tg.call("answerPreCheckoutQuery", pre_checkout_query_id=pcq["id"], ok=ok,
                      **({} if ok else {"error_message": "Hisob eskirgan, qaytadan urinib ko'ring"}))
        return {"ok": True}

    msg = update.get("message") or {}
    chat_type = (msg.get("chat") or {}).get("type")
    if msg and chat_type in ("group", "supergroup"):
        # groups and channel comment threads: answer only when Riko is addressed
        if (msg.get("text") or msg.get("caption")) and not (msg.get("from") or {}).get("is_bot") \
                and group_replies.is_addressed(msg, s.bot_username):
            background.add_task(handle_group_mention, msg)
        return {"ok": True}
    if not msg or chat_type != "private":
        return {"ok": True}

    if sp := msg.get("successful_payment"):
        db = SessionLocal()
        try:
            user, text = handle_successful_payment(db, sp)
        finally:
            db.close()
        if user:
            await tg.send_rich(user.tg_id, f"[[trophy]] To'lov qabul qilindi. {text} [[celebration]]")
        return {"ok": True}

    if msg.get("text"):
        background.add_task(handle_text, msg)
    return {"ok": True}


async def handle_group_mention(msg: dict) -> None:
    chat_id = msg["chat"]["id"]
    if not group_replies.allow(chat_id):
        return
    who = (msg.get("from") or {}).get("first_name") or ""
    text = await group_replies.answer(msg.get("text") or msg.get("caption") or "", who)
    reply = {"reply_parameters": {"message_id": msg["message_id"], "allow_sending_without_reply": True}}
    try:
        await tg.send_rich(chat_id, text, **reply)
    except tg.TelegramError as e:
        log.warning("group reply failed in %s: %s", chat_id, e)


class LiveReply:
    """Shows progress while Riko answers a DM: "typing…" until text arrives, then the
    text itself as a live draft (Bot API sendMessageDraft), refreshed a few times a second.
    The final answer is still sent with sendMessage."""

    INTERVAL = 0.7
    clock = staticmethod(time.monotonic)

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.draft_id = random.randint(1, 2**31 - 1)
        self.drafts = True
        self.last = float("-inf")   # first words show at once
        self.got_text = False
        self._typing: asyncio.Task | None = None

    def start(self) -> None:
        self._typing = asyncio.create_task(self._keep_typing())

    def stop(self) -> None:
        if self._typing:
            self._typing.cancel()

    async def _keep_typing(self) -> None:
        try:
            while not self.got_text:
                try:
                    await tg.call("sendChatAction", chat_id=self.chat_id, action="typing")
                except tg.TelegramError:
                    return
                await asyncio.sleep(4)   # Telegram shows "typing" for ~5 s
        except asyncio.CancelledError:
            pass

    async def update(self, text: str) -> None:
        self.got_text = True
        now = self.clock()
        if not self.drafts or now - self.last < self.INTERVAL or not text.strip():
            return
        self.last = now
        try:
            await tg.call("sendMessageDraft", chat_id=self.chat_id, draft_id=self.draft_id, text=text[-4000:])
        except tg.TelegramError as e:
            self.drafts = False   # not supported here: fall back to the final message only
            log.info("live drafts off for %s: %s", self.chat_id, e)


async def handle_text(msg: dict) -> None:
    tg_user = msg.get("from") or {}
    chat_id = msg["chat"]["id"]
    text = msg["text"]
    db = SessionLocal()
    try:
        user = get_or_create_user(db, tg_user)
        if text.startswith("/start") or text.startswith("/app"):
            await tg.send_rich(chat_id, WELCOME.format(name=user.first_name or "do'stim"),
                               reply_markup=open_app_markup())
            return
        if text.startswith("/new"):
            db.query(Dialog).filter(Dialog.user_id == user.id, Dialog.source == "telegram").update(
                {"source": "telegram_old"})
            db.commit()
            await tg.send_rich(chat_id, "[[notes]] Yangi suhbat boshlandi.")
            return
        dialog = (db.query(Dialog).filter(Dialog.user_id == user.id, Dialog.source == "telegram")
                  .order_by(Dialog.id.desc()).first())
        if dialog is None:
            dialog = Dialog(user_id=user.id, source="telegram", title="Telegram")
            db.add(dialog)
            db.commit()
        live = LiveReply(chat_id)
        live.start()
        try:
            answer, attachments = await agent.run_turn_collect(db, user, dialog, text, on_text=live.update)
        finally:
            live.stop()
        answer = answer or NOT_READY
        if answer:
            await tg.send_message(chat_id, answer)
        for att in attachments:
            try:
                if att["kind"] == "image":
                    await tg.call("sendPhoto", chat_id=chat_id, photo=att["url"])
                elif att["kind"] == "site" and att["url"] not in answer:
                    await tg.send_message(chat_id, f"🌐 {att.get('title') or 'Sayt'}: {att['url']}")
            except tg.TelegramError as e:
                log.warning("sending attachment failed: %s", e)
    except Exception:  # noqa: BLE001
        log.exception("DM handling failed")
        await tg.send_message(chat_id, NOT_READY)
    finally:
        db.close()
