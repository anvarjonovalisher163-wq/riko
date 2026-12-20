"""Riko's poses as Telegram custom (premium) emoji inside message text.

`scripts/make_emoji_pack.py` turns frontend/public/riko/*.webp into a
custom emoji set and writes mood -> custom_emoji_id to EMOJI_FILE.
Texts mark a pose with [[mood]]; rich() turns that into a <tg-emoji> tag,
or into the plain fallback emoji when the pack is missing.

Telegram shows custom emoji from a bot only when the bot's owner has
Telegram Premium (Bot API 9.4); everyone else sees the fallback emoji.
"""
import json
import re
from functools import lru_cache
from html import escape as _escape

from ..config import REPO_ROOT

EMOJI_FILE = REPO_ROOT / "data" / "riko_emoji.json"

FALLBACK = {
    "hello": "👋", "thanks": "🙏", "goodbye": "👋", "coding": "💻", "coding_focus": "💻", "headphones_coding": "🎧",
    "like": "👍", "cool_like": "😎", "cool": "😎", "idea": "💡", "love": "❤️", "celebration": "🎉", "trophy": "🏆",
    "thinking": "🤔", "analytics": "📊", "angry": "😠", "applause": "👏", "clapping": "👏", "checklist": "📋",
    "coffee": "☕", "hot_drink": "🍵", "facepalm": "🤦", "investigation": "🔍", "meditation": "🧘", "music": "🎵",
    "notes": "📝", "rain": "🌧", "reading": "📖", "relax": "😌", "sleep": "😴", "stress": "😰", "surprise": "😮",
}

TOKEN = re.compile(r"\[\[([a-z_]+)\]\]")
TAG = re.compile(r'<tg-emoji emoji-id="\d+">(.*?)</tg-emoji>')


@lru_cache(maxsize=1)
def ids() -> dict[str, str]:
    try:
        return {k: str(v) for k, v in json.loads(EMOJI_FILE.read_text()).items()}
    except (OSError, ValueError):
        return {}


def tag(mood: str) -> str:
    alt = FALLBACK.get(mood, "✨")
    eid = ids().get(mood)
    return f'<tg-emoji emoji-id="{eid}">{alt}</tg-emoji>' if eid else alt


def rich(text: str) -> str:
    """Plain text with [[mood]] tokens -> Telegram HTML."""
    return TOKEN.sub(lambda m: tag(m.group(1)), _escape(text, quote=False))


def escape(text: str) -> str:
    """Plain text for an HTML message, no emoji tokens."""
    return _escape(text, quote=False)


def plain(html_text: str) -> str:
    """Drop custom emoji tags, keeping the fallback emoji."""
    return TAG.sub(r"\1", html_text)
