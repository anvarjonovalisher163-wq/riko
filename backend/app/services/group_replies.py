"""AI-free replies in groups and channel comment threads.

Riko answers only when addressed: its name ("Riko", "Rikoga"...), its @username,
or a reply to one of its messages. Answers come from prompts/group_replies.json.
"""
import ast
import json
import logging
import random
import re
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from ..config import BACKEND_DIR, get_settings

NAME = re.compile(r"(?<![a-z0-9_])(riko|рико)", re.IGNORECASE)
TASHKENT = timezone(timedelta(hours=5))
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


# ---------- keyword replies ----------
# Text and keywords are compared in one plain form, so spelling variants match without listing them:
# Cyrillic is transliterated, apostrophes dropped (o'/o, g'/g), x read as h (xayr/hayr, raxmat/rahmat),
# repeated letters squeezed (salooom/salom), punctuation and emoji ignored.

_CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ",
                ["a", "b", "v", "g", "d", "e", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
                 "u", "f", "h", "ts", "ch", "sh", "sh", "", "i", "", "e", "yu", "ya", "o", "q", "g", "h"]))
_APOSTROPHES = str.maketrans("", "", "'`ʻʼ‘’´")
MAX_PARTS = 3                     # topics answered in one reply
_recent: list[str] = []           # reply templates used lately, so the same words don't come back at once
_riddles: dict[int, str] = {}     # chat -> answer of the riddle Riko asked there


def normalize(text: str) -> str:
    s = "".join(_CYR.get(ch, ch) for ch in text.lower()).translate(_APOSTROPHES).replace("x", "h")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"([a-z])\1+", r"\1", s).strip()


# emoji carry the mood of short messages ("Riko 😭"): read them as the words they stand for
EMOJI_WORDS = {
    "xafaman": "😭😢🥺😞😔😿💔☹🙁😥😓",
    "haha": "😂🤣😹😆😅",
    "xursandman": "😁😄😃😀😊🙂☺🥳🤩😎",
    "sevaman": "❤🧡💛💚💙💜🖤🤍🤎💕💞💓💗💖💘😍🥰😘😻",
    "zor": "👍👏🔥💯🏆⭐🌟✨💪",
    "rahmat": "🙏",
    "salom": "👋🤝",
    "jahlim": "😡😠🤬👿💢",
    "uyqum keldi": "😴💤🥱",
    "hayronman": "😮😲😯🤯😱🙀",
    "nega": "🤔🧐❓❔",
    "uyat": "🤦🙈😳",
    "sovuq": "🥶❄⛄",
    "issiq": "🥵",
    "kasalman": "🤒🤧😷🤕",
    "choy": "☕🍵",
    "ovqat": "🍕🍔🍟🌭🍜🍲🍛🍰🎂🍫🍩🍪",
    "musiqa": "🎵🎶🎧🎤🎸",
    "tabrik": "🎉🎊🎁🎈",
    "kitob": "📚📖📕📗📘",
}
_EMOJI = {ch: word for word, chars in EMOJI_WORDS.items() for ch in chars}


def _emoji_to_words(text: str) -> str:
    return "".join(f" {_EMOJI[ch]} " if ch in _EMOJI else ch for ch in text)


def _without_riko(text: str) -> str:
    text = _emoji_to_words(re.sub(r"@\w+", " ", text))
    return re.sub(r"(?<![a-z0-9])riko[a-z]*", " ", normalize(text)).strip()


def _keyword_pattern(kw: str) -> tuple[re.Pattern, int] | None:
    """A keyword matches at a word start; words of 4+ letters also match with a suffix (salom -> salomlar).
    A leading "=" asks for the whole word only."""
    exact = kw.startswith("=")
    n = normalize(kw.lstrip("="))
    if not n:
        return None
    whole = exact or len(n.split()[-1]) < 4
    return re.compile(r"(?<![a-z0-9])" + re.escape(n) + (r"(?![a-z0-9])" if whole else "")), len(n)


@lru_cache
def _compiled() -> list[tuple[dict, list[tuple[re.Pattern, int]]]]:
    out = []
    for rule in _rules()["rules"]:
        pats = [p for p in (_keyword_pattern(k) for k in rule["keywords"]) if p]
        out.append((rule, pats))
    return out


def matched_rules(text: str, chat_id: int = 0) -> list[dict]:
    """Rules whose keywords are in the text, in the order they appear; weak rules only when nothing else matched.

    A longer keyword wins over a shorter one inside it ("yaxshi ko'raman" over "yaxshi")."""
    norm = _without_riko(text)
    hits = []   # (start, end, rule index)
    for i, (rule, pats) in enumerate(_compiled()):
        if rule.get("riddle_answer") and chat_id not in _riddles:
            continue
        for p, size in pats:
            for m in p.finditer(norm):
                hits.append((m.start(), i, size))
    taken: list[tuple[int, int]] = []
    first: dict[int, int] = {}
    for start, i, size in sorted(hits, key=lambda h: (-h[2], h[0])):
        end = start + size
        if any(start < e and s < end for s, e in taken):
            continue
        taken.append((start, end))
        first[i] = min(first.get(i, start), start)
    rules = [_compiled()[i][0] for i in sorted(first, key=first.get)]
    strong = [r for r in rules if not r.get("weak")]
    return (strong or rules)[:MAX_PARTS]


def _choose(options: list[str], rng) -> str:
    fresh = [o for o in options if o not in _recent] or options
    pick = rng.choice(fresh)
    _recent.append(pick)
    del _recent[:-60]
    return pick


_WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]
_MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]


def _fill(template: str, name: str, now) -> str:
    return (template.replace("{time}", now.strftime("%H:%M")).replace("{weekday}", _WEEKDAYS[now.weekday()])
            .replace("{date}", f"{now.day}-{_MONTHS[now.month - 1]}").replace("{name}", name or "do'stim"))


def _drop_name(template: str) -> str:
    """For the second and later parts of a combined reply: the name was already said."""
    t = re.sub(r"^\{name\}[,!]?\s*", "", template)
    t = re.sub(r",?\s*\{name\}", "", t)
    return t[:1].upper() + t[1:]


_MATH_CUE = re.compile(r"(?<![a-z])(nech|hisob|qancha|bolad|chiqad|=|skolko|how much|plus|minus)")
_MATH = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?(?:\s*[-+*/x×:]\s*\d+(?:[.,]\d+)?)+)(?![\w.])")


def arithmetic(text: str) -> str | None:
    """'12*7', '100 : 4', '2+2' -> 'a = b' (plain + - * / only)."""
    m = _MATH.search(text)
    if not m or len(m.group(1)) > 40 or not _MATH_CUE.search(normalize(text) + (" =" if "=" in text or "?" in text else "")):
        return None
    expr = m.group(1).replace("×", "*").replace("x", "*").replace(":", "/").replace(",", ".")
    nums = re.findall(r"\d+(?:\.\d+)?", expr)
    ops = re.findall(r"[-+*/]", expr)
    if len(ops) != len(nums) - 1:
        return None
    try:
        value = eval(compile(ast.parse(expr, mode="eval"), "<math>", "eval"), {"__builtins__": {}})  # noqa: S307 - digits and + - * / only
    except (ZeroDivisionError, SyntaxError, ValueError):
        return None
    value = round(value, 6)
    shown = int(value) if float(value).is_integer() else value
    return f"{m.group(1).strip()} = {shown}"


def pick_reply(text: str, name: str, rng: random.Random | None = None, chat_id: int = 0) -> tuple[str, str | None]:
    """Return (reply with [[mood]] emoji tokens, mood) for a message that addressed Riko.

    Every topic found in the message gets its answer, in the order the message has them (at most three)."""
    rng = rng or random
    data = _rules()
    now = datetime.now(TASHKENT)
    parts, mood = [], None
    calc = arithmetic(text)
    if calc:
        parts.append(f"{name}, {calc}" if name else calc)
        mood = "analytics"
    for rule in matched_rules(text, chat_id):
        if calc and rule.get("weak"):
            continue
        mood = mood or rule.get("emoji")
        if rule.get("riddles"):
            q, a = rng.choice(rule["riddles"])
            _riddles[chat_id] = a
            template = f"Topishmoq: {q}"
        elif rule.get("riddle_answer"):
            template = f"Javobi — {_riddles.pop(chat_id)}! Yana bittasini aytaymi?"
        else:
            template = _choose(rule["replies"], rng)
        if parts:
            template = re.sub(r"\s*\[\[\w+\]\]", "", _drop_name(template))   # one emoji per reply is enough
        parts.append(_fill(template, name, now))
    if not parts:
        if chat_id in _riddles and normalize(_riddles[chat_id]) in _without_riko(text).split():
            parts.append(f"To'g'ri, {name or 'barakalla'}! Javob — {_riddles.pop(chat_id)}. Yana topishmoq kerakmi? [[trophy]]")
            mood = "trophy"
        else:
            fb = data["fallback"]
            parts.append(_fill(_choose(fb["replies"], rng), name, now))
            mood = fb.get("emoji")
    return with_emoji(" ".join(parts), mood), mood


def allow(chat_id: int, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    if now - _last_reply.get(chat_id, -1e9) < COOLDOWN_SECONDS:
        return False
    _last_reply[chat_id] = now
    return True


GROUP_SYSTEM = (
    "Sen Riko — o'zbek tilidagi quvnoq va aqlli AI yordamchisan. Seni Telegram guruhida yoki kanal "
    "izohida nomingni aytib chaqirishdi. Savolga o'zing shu yerda aniq va foydali javob ber: maslahat, "
    "tushuntirish, misol, mashq — hammasini guruhning o'zida qila olasan. Javob qisqa bo'lsin "
    "(odatda 2-6 gap, kerak bo'lsa qisqa ro'yxat), Markdown belgilarisiz oddiy matn. Savol qaysi tilda "
    "bo'lsa, o'sha tilda javob ber (odatda o'zbekcha). Agar odam o'zing yozgan oldingi xabaringga javob "
    "qaytarayotgan bo'lsa, suhbatni davom ettir. Siyosat, haqorat va shaxsiy ma'lumotlarga aralashma. "
    "Faqat sayt, bot, rasm, video yasash yoki eslatma qo'yish kabi ishlar uchun shaxsiy chatga taklif qil."
)

log = logging.getLogger("riko.group")


def prompt_for(text: str, name: str, context: str = "") -> str:
    who = name or "Foydalanuvchi"
    if context:
        return f"Javob berilayotgan xabar:\n{context[:1500]}\n\n{who} yozdi: {text}"
    return f"{who} yozdi: {text}"


async def answer(text: str, name: str, context: str = "", chat_id: int = 0) -> str:
    """Reply text with [[mood]] emoji tokens: AI when free AI is configured, fixed replies otherwise or on error."""
    from ..llm import free   # local import: keeps this module light for tests
    rule_text, mood = pick_reply(text, name, chat_id=chat_id)
    if not (get_settings().group_ai_replies and free.enabled()):
        return rule_text
    try:
        # room for the model's hidden thinking too: a small cap left Gemini with an empty answer
        ai = await free.complete(GROUP_SYSTEM, prompt_for(text, name, context), max_tokens=2500)
    except Exception as e:  # noqa: BLE001 - rate limits on free tiers are normal
        log.warning("group AI reply failed, using a fixed reply: %s", e)
        return rule_text
    if not ai:
        log.warning("group AI reply was empty, using a fixed reply")
        return rule_text
    ai = ai.replace("**", "").replace("[[", "[").replace("]]", "]")
    return with_emoji(ai[:2500], mood)
