"""AI-free replies in groups and channel comment threads.

Riko answers only when addressed: its name ("Riko", "Rikoga"...), its @username,
or a reply to one of its messages. Answers come from prompts/group_replies.json.
"""
import json
import random
import re
import time
from functools import lru_cache

from ..config import BACKEND_DIR

NAME = re.compile(r"(?<![a-z0-9_])(riko|рико)", re.IGNORECASE)
COOLDOWN_SECONDS = 8          # at most one answer per chat in this window, against spam loops
_last_reply: dict[int, float] = {}


@lru_cache
def _rules() -> dict:
    return json.loads((BACKEND_DIR / "app" / "prompts" / "group_replies.json").read_text(encoding="utf-8"))


def is_addressed(msg: dict, bot_username: str) -> bool:
    text = msg.get("text") or msg.get("caption") or ""
    uname = bot_username.lower().lstrip("@")
    reply_from = ((msg.get("reply_to_message") or {}).get("from") or {})
    if uname and (reply_from.get("username") or "").lower() == uname:
        return True
    if uname and f"@{uname}" in text.lower():
        return True
    return bool(NAME.search(text))


def pick_reply(text: str, name: str, rng: random.Random | None = None) -> tuple[str, str | None]:
    """Return (reply text, sticker mood or None) for a message that addressed Riko."""
    rng = rng or random
    low = f" {text.lower()} "
    data = _rules()
    rule = next((r for r in data["rules"] if any(k in low for k in r["keywords"])), data["fallback"])
    return rng.choice(rule["replies"]).format(name=name or "do'stim"), rule.get("sticker")


def allow(chat_id: int, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    if now - _last_reply.get(chat_id, -1e9) < COOLDOWN_SECONDS:
        return False
    _last_reply[chat_id] = now
    return True
