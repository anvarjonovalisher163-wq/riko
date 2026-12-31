"""Giveaways in a channel's comment thread.

Riko is an admin of the discussion group, so Telegram sends it every comment. It keeps
them per channel post (14 days, 60 for giveaways), so a draw can start from the very
first comment even if the admin types /konkurs late. A post whose text has #konkurs is
a giveaway from the moment it lands in the group.

Rules: one comment per person. Anyone who comments twice or more is out. Admins, bots
and comments sent as a channel do not take part. The winner must be subscribed to the
channel (Riko has to be an admin there too, with no rights needed).

Admin commands, written in the post's comments:
  /konkurs      mark this post a giveaway (comments are counted from the first one)
  /golib [n]    draw n winners at random (default 1), skipping anyone not subscribed
  /raqam N      show participant №N (a number from any outside random tool)
  /stop         stop counting new comments
  /royxat       send the numbered list of participants to the admin privately
  /ishtirokchilar  post the numbered list in the comments, for everyone
  /top [n]      the n comments with the most reactions (default 10)
  /golib reaksiya  the comment with the most reactions wins

Reactions are counted from the moment Riko gets them (Telegram cannot tell a bot the
reactions a message already had). A person's reaction on their own comment does not
count, nor does one from anyone not subscribed to the channel; every other reaction
does, three emoji from one person being three.
"""
import asyncio
import logging
import re
import secrets
import time
from dataclasses import dataclass, field
from datetime import timedelta
from html import escape, unescape

import httpx
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import CommentReaction, GroupComment, GroupThread, utcnow
from . import tg

log = logging.getLogger(__name__)

TAG = "#konkurs"
COMMANDS = {"konkurs", "golib", "raqam", "stop", "royxat", "ishtirokchilar", "top", "reaksiya", "qoidalar"}
RULE_WORDS = ("qoida", "shart", "правил", "услови")   # "Riko, konkurs shartlari qanday?"
PUBLIC = {"qoidalar"}          # anyone may ask; the rest are for admins
RULES_COOLDOWN = 60            # seconds between rule posts in one thread
_rules_sent: dict[tuple[int, int], float] = {}

RULES = (
    "📜 Konkurs qoidalari\n\n"
    "1. Har kim post izohiga faqat bir marta yozadi. Ikki yoki undan ko'p marta yozgan "
    "(boshqalarning izohiga javob ham) hisobdan butunlay chiqadi. Riko'ga yozilgan xabarlar "
    "(\"Riko\", \"Riko salom\", Riko'ning javobiga javob) hisoblanmaydi.\n"
    "2. Izohlar birinchisidan boshlab yozilish tartibida raqamlanadi. Raqam faqat qoidaga "
    "to'g'ri kelgan ishtirokchilarga beriladi.\n"
    "3. G'olib kanalga obuna bo'lishi shart. Obuna bo'lmagan yoki izohini o'chirgan odam "
    "o'tkazib yuboriladi va keyingisi tanlanadi.\n"
    "4. Adminlar, botlar va kanal nomidan yozilgan izohlar ishtirok etmaydi.\n"
    "5. Tasodifiy g'olibni Riko kriptografik tasodifiy son bilan tanlaydi: natijani hech kim "
    "oldindan bilmaydi va o'zgartira olmaydi. Bir odam ikki marta g'olib bo'lmaydi.\n"
    "6. Reaksiya bo'yicha konkursda har bir reaksiya hisoblanadi (bir odamning 3 ta reaksiyasi "
    "3 ta). O'z izohiga qo'yilgan va kanalga obuna bo'lmaganlarning reaksiyasi hisoblanmaydi. "
    "Teng bo'lsa, oldin yozilgan izoh yutadi."
)
TOP_DEFAULT, TOP_MAX = 10, 30
KEEP = timedelta(days=14)
KEEP_GIVEAWAY = timedelta(days=60)
MAX_WINNERS = 10
ADMIN_STATUSES = {"creator", "administrator"}
NEED_ADMIN = ("Kanalga obunani tekshira olmadim: Riko kanalda ham admin bo'lishi kerak "
              "(hech qanday huquq shart emas). Kanal sozlamalari → Administratorlar → Riko'ni qo'shing.")


class NeedChannelAdmin(Exception):
    pass


# ---------- recording ----------

def _text(msg: dict) -> str:
    return msg.get("text") or msg.get("caption") or ""


def channel_post(fwd: dict) -> tuple[int, str]:
    """(post id in the channel, channel @username) of a post copied into the discussion group."""
    origin = fwd.get("forward_origin") or {}
    chat = origin.get("chat") or fwd.get("forward_from_chat") or fwd.get("sender_chat") or {}
    return int(origin.get("message_id") or fwd.get("forward_from_message_id") or 0), chat.get("username") or ""


def fill_post(thread: GroupThread, fwd: dict) -> None:
    if not thread.post_id:
        thread.post_id, thread.channel_username = channel_post(fwd)


def find_root(db: Session, msg: dict) -> GroupThread | None:
    """The channel post thread this message belongs to, if any."""
    chat_id = msg["chat"]["id"]
    tid = msg.get("message_thread_id")
    if tid:
        t = db.query(GroupThread).filter_by(chat_id=chat_id, root_id=tid).first()
        if t:
            return t
    reply = msg.get("reply_to_message") or {}
    if reply.get("is_automatic_forward"):
        t = db.query(GroupThread).filter_by(chat_id=chat_id, root_id=reply["message_id"]).first()
        if not t:  # the post came before Riko kept threads: start from what we see now
            t = GroupThread(chat_id=chat_id, root_id=reply["message_id"],
                            channel_id=(reply.get("sender_chat") or {}).get("id", 0),
                            giveaway=TAG in _text(reply).lower())
            db.add(t)
        fill_post(t, reply)
        db.commit()
        return t
    if reply:
        c = db.query(GroupComment).filter_by(chat_id=chat_id, message_id=reply["message_id"]).first()
        if c:
            return db.query(GroupThread).filter_by(chat_id=chat_id, root_id=c.root_id).first()
    return None


def addressed_to_riko(msg: dict) -> bool:
    """"Riko", "Riko salom", @username or a reply to Riko: a chat with the bot, not a giveaway entry."""
    from . import group_replies
    return group_replies.is_addressed(msg, get_settings().bot_username)


def record(db: Session, msg: dict) -> GroupThread | None:
    """Store a discussion-group message: a new channel post opens a thread, a comment joins one."""
    chat_id = msg["chat"]["id"]
    if msg.get("is_automatic_forward"):
        if not db.query(GroupThread).filter_by(chat_id=chat_id, root_id=msg["message_id"]).first():
            post_id, uname = channel_post(msg)
            db.add(GroupThread(chat_id=chat_id, root_id=msg["message_id"],
                               channel_id=(msg.get("sender_chat") or {}).get("id", 0), post_id=post_id,
                               channel_username=uname, giveaway=TAG in _text(msg).lower()))
            db.commit()
        return None
    thread = find_root(db, msg)
    reply = msg.get("reply_to_message") or {}
    if thread and not thread.post_id and reply.get("is_automatic_forward"):
        fill_post(thread, reply)   # threads kept before post ids were: learn it from a comment
        db.commit()
    if not thread or _text(msg).startswith("/") or addressed_to_riko(msg):
        return thread   # commands and talk with Riko are not entries
    if thread.closed_at:
        return thread
    sender_chat = msg.get("sender_chat")
    user = msg.get("from") or {}
    if sender_chat:
        if sender_chat.get("id") in (chat_id, thread.channel_id):   # the channel itself or an anonymous admin
            return thread
        sid, person = sender_chat["id"], False
        name, uname = sender_chat.get("title") or "", sender_chat.get("username") or ""
    else:
        if user.get("is_bot") or not user.get("id"):
            return thread
        sid, person = user["id"], True
        name = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)
        uname = user.get("username") or ""
    album = str(msg.get("media_group_id") or "")[:32]
    if album and db.query(GroupComment.id).filter_by(chat_id=chat_id, root_id=thread.root_id,
                                                     sender_id=sid, album=album).first():
        return thread   # the other pictures of one album are the same comment
    db.add(GroupComment(chat_id=chat_id, root_id=thread.root_id, message_id=msg["message_id"], sender_id=sid, album=album,
                        is_person=person, name=name[:128], username=uname[:64], text=_text(msg)[:300]))
    db.commit()
    return thread


def purge(db: Session) -> int:
    """Drop old threads and their comments: 14 days, or 60 for giveaways."""
    now = utcnow()
    gone = 0
    for t in db.query(GroupThread).all():
        if t.created_at < now - (KEEP_GIVEAWAY if t.giveaway else KEEP):
            ids = [m for (m,) in db.query(GroupComment.message_id).filter_by(chat_id=t.chat_id, root_id=t.root_id)]
            if ids:
                db.query(CommentReaction).filter(CommentReaction.chat_id == t.chat_id,
                                                 CommentReaction.message_id.in_(ids)).delete(synchronize_session=False)
            gone += db.query(GroupComment).filter_by(chat_id=t.chat_id, root_id=t.root_id).delete()
            db.delete(t)
    db.commit()
    return gone


# ---------- the draw ----------

@dataclass
class Tally:
    eligible: list[GroupComment] = field(default_factory=list)
    people: int = 0
    doubled: int = 0        # wrote twice or more: out
    channels: int = 0       # wrote as a channel: out
    admins: int = 0


def tally(db: Session, thread: GroupThread, admin_ids: set[int]) -> Tally:
    q = db.query(GroupComment).filter_by(chat_id=thread.chat_id, root_id=thread.root_id)
    if thread.closed_at:
        q = q.filter(GroupComment.created_at <= thread.closed_at)
    by_sender: dict[int, list[GroupComment]] = {}
    for c in q.order_by(GroupComment.message_id).all():
        by_sender.setdefault(c.sender_id, []).append(c)
    out = Tally(people=len(by_sender))
    for sid, rows in by_sender.items():
        if sid in admin_ids:
            out.admins += 1
        elif not rows[0].is_person:
            out.channels += 1
        elif len(rows) > 1:
            out.doubled += 1
        else:
            out.eligible.append(rows[0])
    out.eligible.sort(key=lambda c: c.message_id)
    return out


async def admin_ids(chat_id: int) -> set[int]:
    try:
        admins = await tg.call("getChatAdministrators", chat_id=chat_id)
    except tg.TelegramError as e:
        log.warning("getChatAdministrators %s failed: %s", chat_id, e)
        return set()
    return {a["user"]["id"] for a in admins}


def need_admin(e: Exception) -> str:
    """The fix to make, with Telegram's own words, so a different cause shows itself."""
    log.warning("channel subscription check failed: %s", e)
    return f"{NEED_ADMIN}\n\n<i>Telegram javobi: {escape(str(e))[:200]}</i>"


# Telegram's ways of saying "this person is not in the channel" (not an error of ours)
NOT_MEMBER = ("user not found", "member not found", "participant_id_invalid", "user_not_participant",
              "not a member", "user_id_invalid")
_member_cache: dict[tuple[int, int], tuple[float, bool]] = {}
MEMBER_CACHE_SECONDS = 600


async def is_subscribed(channel_id: int, user_id: int) -> bool:
    """getChatMember on the channel. Telegram's flood limit (429) is waited out, answers are kept 10 minutes."""
    if not channel_id:
        raise NeedChannelAdmin("bu post qaysi kanaldan kelgani aniqlanmadi")
    key, now = (channel_id, user_id), time.monotonic()
    if key in _member_cache and now - _member_cache[key][0] < MEMBER_CACHE_SECONDS:
        return _member_cache[key][1]
    for attempt in range(4):
        try:
            m = await tg.call("getChatMember", chat_id=channel_id, user_id=user_id)
            break
        except tg.TelegramError as e:
            text = str(e).lower()
            if any(x in text for x in NOT_MEMBER):
                _member_cache[key] = (now, False)
                return False
            wait = re.search(r"retry after (\d+)", text)
            if ("too many requests" in text or wait) and attempt < 3:
                await asyncio.sleep(min(int(wait.group(1)) if wait else 2, 30) + 0.5)
                continue
            raise NeedChannelAdmin(str(e)) from e
        except httpx.HTTPError as e:   # a network hiccup, not a missing right
            if attempt < 3:
                await asyncio.sleep(1)
                continue
            raise NeedChannelAdmin(f"tarmoq xatosi: {e}") from e
    ok = m.get("status") in ("creator", "administrator", "member") or bool(
        m.get("status") == "restricted" and m.get("is_member"))
    _member_cache[key] = (now, ok)
    return ok


async def channel_of(db: Session, thread: GroupThread) -> int:
    """The channel the post came from; for threads stored without it, the group's linked channel."""
    if not thread.channel_id:
        try:
            thread.channel_id = (await tg.call("getChat", chat_id=thread.chat_id)).get("linked_chat_id") or 0
            db.commit()
        except tg.TelegramError:
            pass
    return thread.channel_id


def who(c: GroupComment) -> str:
    link = f'<a href="tg://user?id={c.sender_id}">{escape(c.name or "ishtirokchi")}</a>'
    return f"{link} (@{escape(c.username)})" if c.username else link


def summary(t: Tally) -> str:
    out = f"Ishtirokchilar: {len(t.eligible)}"
    if t.doubled:
        out += f"\nIkki marta yozgani uchun chiqarildi: {t.doubled}"
    if t.channels:
        out += f"\nKanal nomidan yozgani uchun hisoblanmadi: {t.channels}"
    return out


async def say(chat_id: int, reply_to: int, html: str, strict: bool = False) -> bool:
    """Reply in the thread. strict: fail (False) if the message replied to is gone."""
    # never cut the HTML: Telegram's 4096 limit counts the visible text, and a cut tag breaks the message
    params = dict(chat_id=chat_id, disable_web_page_preview=True,
                  reply_parameters={"message_id": reply_to, "allow_sending_without_reply": not strict})
    try:
        await tg.call("sendMessage", text=html, parse_mode="HTML", **params)
        return True
    except tg.TelegramError as e:
        if strict and "not found" in str(e).lower():
            return False
        log.warning("giveaway reply in %s failed, retrying as plain text: %s", chat_id, e)
    try:   # the words matter more than the links
        await tg.call("sendMessage", text=unescape(re.sub(r"<[^>]+>", "", html))[:4096], **params)
        return True
    except tg.TelegramError as e:
        log.warning("giveaway plain reply in %s failed: %s", chat_id, e)
        return False


# ---------- reactions ----------

def reaction_key(r: dict) -> str:
    if r.get("type") == "emoji":
        return r.get("emoji", "")
    if r.get("type") == "custom_emoji":
        return "custom:" + str(r.get("custom_emoji_id", ""))
    return r.get("type", "")   # "paid" (Stars)


def record_reaction(db: Session, upd: dict) -> bool:
    """Apply a message_reaction update: the person's reactions on that message become new_reaction."""
    chat_id, mid = upd["chat"]["id"], upd["message_id"]
    user = upd.get("user") or {}
    if not user.get("id") or user.get("is_bot"):
        return False   # anonymous admins and channels (actor_chat) are not people
    if not db.query(GroupComment.id).filter_by(chat_id=chat_id, message_id=mid).first():
        return False   # only comments under channel posts are counted
    db.query(CommentReaction).filter_by(chat_id=chat_id, message_id=mid, reactor_id=user["id"]).delete()
    for key in dict.fromkeys(reaction_key(r) for r in upd.get("new_reaction") or []):
        if key:
            db.add(CommentReaction(chat_id=chat_id, message_id=mid, reactor_id=user["id"], emoji=key[:64]))
    db.commit()
    return True


async def reaction_scores(db: Session, thread: GroupThread, t: Tally) -> list[tuple[GroupComment, int]]:
    """(comment, reactions) for every participant's comment, most first; ties go to the earlier comment.

    Every reaction counts (one person's three emoji are three), except a person's reactions on
    their own comment and reactions from anyone not subscribed to the channel.
    """
    ids = {c.message_id: c for c in t.eligible}
    rows = [r for r in db.query(CommentReaction).filter(CommentReaction.chat_id == thread.chat_id,
                                                        CommentReaction.message_id.in_(list(ids) or [0]))
            if r.reactor_id != ids[r.message_id].sender_id]
    gate = asyncio.Semaphore(4)   # gentle with Telegram's flood limit
    channel = await channel_of(db, thread)

    async def check(rid: int) -> tuple[int, bool]:
        async with gate:
            return rid, await is_subscribed(channel, rid)

    subscribed = {rid for rid, ok in await asyncio.gather(*(check(r) for r in {r.reactor_id for r in rows})) if ok}
    score = dict.fromkeys(ids, 0)
    for r in rows:
        if r.reactor_id in subscribed:
            score[r.message_id] += 1
    return sorted(((ids[m], n) for m, n in score.items()), key=lambda x: (-x[1], x[0].message_id))


# ---------- commands ----------

def parse_command(text: str) -> tuple[str, str] | None:
    if not text.startswith("/"):
        return None
    head, _, rest = text[1:].partition(" ")
    name, _, bot = head.partition("@")
    me = get_settings().bot_username.lower().lstrip("@")
    if name.lower() not in COMMANDS or (bot and bot.lower() != me):
        return None
    return name.lower(), rest.strip()


async def sender_is_admin(msg: dict, thread: GroupThread | None) -> bool:
    chat_id = msg["chat"]["id"]
    sc = (msg.get("sender_chat") or {}).get("id")
    if sc and (sc == chat_id or (thread and sc == thread.channel_id)):
        return True
    uid = (msg.get("from") or {}).get("id")
    if not uid or sc:
        return False
    try:
        m = await tg.call("getChatMember", chat_id=chat_id, user_id=uid)
    except tg.TelegramError:
        return False
    return m.get("status") in ADMIN_STATUSES


async def send_rules(msg: dict, thread: GroupThread | None, now: float | None = None) -> None:
    import time
    now = time.monotonic() if now is None else now
    key = (msg["chat"]["id"], thread.root_id if thread else 0)
    if now - _rules_sent.get(key, -1e9) < RULES_COOLDOWN:
        return
    _rules_sent[key] = now
    await say(msg["chat"]["id"], msg["message_id"], escape(RULES))


def asks_rules(msg: dict) -> bool:
    text = _text(msg).lower()
    return any(w in text for w in RULE_WORDS) and addressed_to_riko(msg)


async def handle_command(db: Session, msg: dict, thread: GroupThread | None, cmd: str, arg: str) -> None:
    chat_id, mid = msg["chat"]["id"], msg["message_id"]
    if cmd in PUBLIC:
        await send_rules(msg, thread)
        return
    if not await sender_is_admin(msg, thread):
        return
    if not thread:
        await say(chat_id, mid, "Bu buyruqni konkurs postining izohlarida yozing.")
        return

    if cmd == "konkurs":
        thread.giveaway, thread.closed_at = True, None
        db.commit()
        n = db.query(GroupComment).filter_by(chat_id=chat_id, root_id=thread.root_id).count()
        await say(chat_id, mid, f"🎁 Konkurs belgilandi. Izohlar birinchisidan boshlab hisoblanadi, hozir {n} ta izoh bor.\n"
                                "Qoida: har kim bir marta yozadi, ikki marta yozgan hisobdan chiqadi.")
        return
    if cmd == "stop":
        thread.giveaway, thread.closed_at = True, utcnow()
        db.commit()
        t = tally(db, thread, await admin_ids(chat_id))
        await say(chat_id, mid, f"⏹ Konkurs yopildi, bundan keyingi izohlar hisoblanmaydi.\n{summary(t)}")
        return

    t = tally(db, thread, await admin_ids(chat_id))
    if cmd == "royxat":
        await send_list(msg, thread, t)
        return
    if cmd == "ishtirokchilar":
        await post_list(msg, thread, t)
        return
    if not t.eligible:
        await say(chat_id, mid, "Hali ishtirokchi yo'q.")
        return

    if cmd in ("top", "reaksiya") or (cmd == "golib" and arg.lower().startswith("reak")):
        try:
            scores = await reaction_scores(db, thread, t)
        except NeedChannelAdmin as e:
            await say(chat_id, mid, need_admin(e))
            return
        number = {c.message_id: i for i, c in enumerate(t.eligible, 1)}
        if cmd in ("top", "reaksiya"):
            n = min(int(arg), TOP_MAX) if arg.isdigit() and int(arg) > 0 else TOP_DEFAULT
            rows = [f"{i}. №{number[c.message_id]} {who(c)}: {k} ta" for i, (c, k) in enumerate(scores[:n], 1) if k]
            await say(chat_id, mid, ("🏆 Eng ko'p reaksiya yig'gan izohlar\n" + "\n".join(rows)) if rows
                      else "Hali hisoblangan reaksiya yo'q.")
            return
        done = set(thread.winners or [])
        for c, k in scores:
            if not k:
                break
            if c.message_id in done:
                continue
            try:
                if not await is_subscribed(await channel_of(db, thread), c.sender_id):
                    continue
            except NeedChannelAdmin as e:
                await say(chat_id, mid, need_admin(e))
                return
            if await say(chat_id, c.message_id, f"🏆 Eng ko'p reaksiya: №{number[c.message_id]}, {who(c)}, {k} ta reaksiya\n"
                                                f"{summary(t)}", strict=True):
                thread.winners = list(thread.winners or []) + [c.message_id]
                db.commit()
                return
        await say(chat_id, mid, "Reaksiya yig'gan, shartga to'g'ri keladigan izoh topilmadi.")
        return

    if cmd == "raqam":
        if not arg.isdigit() or not 1 <= int(arg) <= len(t.eligible):
            await say(chat_id, mid, f"Raqamni 1 dan {len(t.eligible)} gacha yozing, masalan: /raqam 7")
            return
        n = int(arg)
        c = t.eligible[n - 1]
        try:
            ok = await is_subscribed(await channel_of(db, thread), c.sender_id)
        except NeedChannelAdmin as e:
            await say(chat_id, mid, need_admin(e))
            return
        if not ok:
            await say(chat_id, mid, f"№{n}: {who(c)} kanalga obuna emas, boshqa raqam oling.")
            return
        if not await say(chat_id, c.message_id, f"🎉 №{n}: {who(c)}\n{summary(t)}", strict=True):
            await say(chat_id, mid, f"№{n} izohi o'chirilgan, boshqa raqam oling.")
        return

    # golib
    want = min(int(arg), MAX_WINNERS) if arg.isdigit() and int(arg) > 0 else 1
    number = {c.message_id: i for i, c in enumerate(t.eligible, 1)}
    pool = [c for c in t.eligible if c.message_id not in set(thread.winners or [])]
    order = secrets.SystemRandom().sample(pool, len(pool))
    won, skipped = [], []
    for c in order:
        if len(won) >= want:
            break
        try:
            if not await is_subscribed(await channel_of(db, thread), c.sender_id):
                skipped.append(f"№{number[c.message_id]} obuna emas")
                continue
        except NeedChannelAdmin as e:
            await say(chat_id, mid, need_admin(e))
            return
        place = f"{len(won) + 1}-g'olib" if want > 1 else "G'olib"
        if await say(chat_id, c.message_id, f"🎉 {place}: №{number[c.message_id]}, {who(c)}\n{summary(t)}", strict=True):
            won.append(c.message_id)
        else:
            skipped.append(f"№{number[c.message_id]} izohi o'chirilgan")
    thread.winners = list(thread.winners or []) + won
    db.commit()
    if not won:
        await say(chat_id, mid, "G'olib topilmadi: qolgan ishtirokchilarning hech biri shartga to'g'ri kelmadi.")
    elif skipped:
        await say(chat_id, mid, "Qayta tanlandi: " + ", ".join(skipped) + ".")


def _internal(chat_id: int) -> str:
    """-1001234567890 -> 1234567890, the id t.me/c/ links use."""
    s = str(chat_id)
    return s[4:] if s.startswith("-100") else s.lstrip("-")


_group_usernames: dict[int, str] = {}


async def group_username(chat_id: int) -> str:
    if chat_id not in _group_usernames:
        try:
            _group_usernames[chat_id] = (await tg.call("getChat", chat_id=chat_id)).get("username") or ""
        except tg.TelegramError:
            return ""
    return _group_usernames[chat_id]


def comment_link(thread: GroupThread, c: GroupComment, group_uname: str = "") -> str:
    """A link that opens this comment: under the channel post when its id is known, else in the group."""
    if thread.post_id:
        where = thread.channel_username or f"c/{_internal(thread.channel_id)}"
        return f"https://t.me/{where}/{thread.post_id}?comment={c.message_id}"
    where = group_uname or f"c/{_internal(thread.chat_id)}"
    return f"https://t.me/{where}/{c.message_id}?thread={thread.root_id}"


async def list_lines(thread: GroupThread, t: Tally) -> list[tuple[str, int]]:
    """(HTML line, visible length): each name opens that person's comment."""
    gu = "" if thread.post_id else await group_username(thread.chat_id)
    head = [f"Konkurs ishtirokchilari ({len(t.eligible)} kishi)", *summary(t).split("\n"), ""]
    out = [(escape(x), len(x)) for x in head]
    for i, c in enumerate(t.eligible, 1):
        name = c.name or "ishtirokchi"
        tail = f" (@{c.username})" if c.username else ""
        out.append((f'№{i}. <a href="{comment_link(thread, c, gu)}">{escape(name)}</a>{escape(tail)}',
                    len(f"№{i}. {name}{tail}")))
    return out


LIST_LINES = 40   # per message: each line holds a link (and maybe an @username); keep entities well under Telegram's cap


def chunks(lines: list[tuple[str, int]], limit: int = 3500, max_lines: int = LIST_LINES) -> list[str]:
    """Join HTML lines into messages whose visible text and link count stay under Telegram's limits."""
    parts, cur, size = [], [], 0
    for html, n in lines:
        if cur and (size + n + 1 > limit or len(cur) >= max_lines):
            parts.append("\n".join(cur))
            cur, size = [], 0
        cur.append(html)
        size += n + 1
    if cur:
        parts.append("\n".join(cur))
    return parts


async def post_list(msg: dict, thread: GroupThread, t: Tally) -> None:
    """The numbered list in the thread, a few long messages (never one per participant)."""
    for part in chunks(await list_lines(thread, t)):
        await say(msg["chat"]["id"], msg["message_id"], part)


async def send_list(msg: dict, thread: GroupThread, t: Tally) -> None:
    chat_id = msg["chat"]["id"]
    parts = chunks(await list_lines(thread, t))
    uid = (msg.get("from") or {}).get("id")
    if uid and not msg.get("sender_chat"):
        try:
            for part in parts:
                await tg.call("sendMessage", chat_id=uid, text=part, parse_mode="HTML",
                              disable_web_page_preview=True)
            await say(chat_id, msg["message_id"], "📋 Ro'yxatni shaxsiyga yubordim.")
            return
        except tg.TelegramError:
            await say(chat_id, msg["message_id"],
                      f"Shaxsiyga yubora olmadim: avval @{get_settings().bot_username.lstrip('@')} ga /start bosing.")
            return
    for part in parts:   # anonymous admin: no private chat to send to
        await say(chat_id, thread.root_id, part)


async def handle(db: Session, msg: dict) -> bool:
    """Record the message; run a giveaway command. True when the message was a command for Riko."""
    parsed = parse_command(_text(msg))
    if not parsed and not msg.get("is_automatic_forward") and asks_rules(msg):
        # "Riko, qoidalar qanaqa?": a question to Riko, not an entry, so it is not recorded
        await send_rules(msg, find_root(db, msg))
        return True
    thread = record(db, msg)
    if not parsed:
        return False
    await handle_command(db, msg, thread, *parsed)
    return True
