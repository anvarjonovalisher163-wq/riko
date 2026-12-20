"""AI-free replies in groups and channel comment threads.

Riko answers only when addressed: its name ("Riko", "Rikoga"...), its @username,
or a reply to one of its messages. Answers come from prompts/group_replies.json.
"""
import json
import random
import re
import time
from functools import lru_cache

from ..config import BACKEND_DIR, get_settings

NAME = re.compile(r"(?<![a-z0-9_])(riko|рико)", re.IGNORECASE)
COOLDOWN_SECONDS = 8          # at most one answer per chat in this window, against spam loops
_last_reply: dict[int, float] = {}


@lru_cache
def _rules() -> dict:
    return json.loads((BACKEND_DIR / "app" / "prompts" / "group_replies.json").read_text(encoding="utf-8"))


def from_person(msg: dict) -> bool:
    """True for messages written by people, including ones sent as a channel or as an anonymous admin.

    Telegram puts its service bots (Channel_Bot, GroupAnonymousBot) in "from" for those, with the real
    sender in "sender_chat"; channel posts auto-forwarded into the discussion group are skipped.
    """
    if msg.get("is_automatic_forward"):
        return False
    if msg.get("sender_chat"):
        return True
    return not (msg.get("from") or {}).get("is_bot")


def sender_name(msg: dict) -> str:
    chat = msg.get("sender_chat") or {}
    if chat and chat.get("id") != (msg.get("chat") or {}).get("id"):
        return chat.get("title") or ""
    return "" if chat else (msg.get("from") or {}).get("first_name") or ""


def is_addressed(msg: dict, bot_username: str) -> bool:
    text = msg.get("text") or msg.get("caption") or ""
    uname = bot_username.lower().lstrip("@")
    reply_from = ((msg.get("reply_to_message") or {}).get("from") or {})
    if uname and (reply_from.get("username") or "").lower() == uname:
        return True
    if uname and f"@{uname}" in text.lower():
        return True
    return bool(NAME.search(text))


def with_emoji(reply: str, mood: str | None) -> str:
    """Put the rule's Riko emoji in the reply unless the reply already places one."""
    if not mood or "[[" in reply:
        return reply
    return f"{reply} [[{mood}]]"


def pick_reply(text: str, name: str, rng: random.Random | None = None) -> tuple[str, str | None]:
    """Return (reply text with [[mood]] emoji tokens, the rule's mood) for a message that addressed Riko."""
    rng = rng or random
    low = f" {text.lower()} "
    data = _rules()
    rule = next((r for r in data["rules"] if any(k in low for k in r["keywords"])), data["fallback"])
    mood = rule.get("emoji")
    return with_emoji(rng.choice(rule["replies"]).format(name=name or "do'stim"), mood), mood


def allow(chat_id: int, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    if now - _last_reply.get(chat_id, -1e9) < COOLDOWN_SECONDS:
        return False
    _last_reply[chat_id] = now
    return True


GROUP_SYSTEM = (
    "Sen Riko — o'zbek tilidagi quvnoq AI yordamchisan. Seni Telegram guruhida yoki kanal izohida "
    "nomingni aytib chaqirishdi. Qisqa javob ber: 1-3 gap, do'stona, foydali. Savol qaysi tilda "
    "bo'lsa, o'sha tilda javob ber (odatda o'zbekcha). Siyosat, haqorat va shaxsiy ma'lumotlarga "
    "aralashma. Uzun ishlar (sayt, rasm, eslatma) uchun foydalanuvchini shaxsiy chatga taklif qil."
)


async def answer(text: str, name: str) -> str:
    """Reply text with [[mood]] emoji tokens: AI when free AI is configured, fixed replies otherwise or on error."""
    from ..llm import free   # local import: keeps this module light for tests
    rule_text, mood = pick_reply(text, name)
    if not (get_settings().group_ai_replies and free.enabled()):
        return rule_text
    try:
        ai = await free.complete(GROUP_SYSTEM, f"{name or 'Foydalanuvchi'} yozdi: {text}", max_tokens=400)
    except Exception:  # noqa: BLE001 - rate limits on free tiers are normal
        return rule_text
    if not ai:
        return rule_text
    return with_emoji(ai[:1500].replace("[[", "[").replace("]]", "]"), mood)
