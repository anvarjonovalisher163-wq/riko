"""Reminders: "remind me tomorrow at 9", "every 2 hours", "every morning"."""
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from .. import billing
from ..config import get_settings, load_prompt
from ..llm import claude, free
from ..models import Reminder, User, utcnow
from . import tg

log = logging.getLogger(__name__)

REPEATS = {"none": None, "hourly": 60, "daily": 1440, "weekly": 10080}
MIN_INTERVAL = 30          # minutes; protects users (and credits) from spam
MAX_ACTIVE = 30


class ReminderError(ValueError):
    pass


def tz(user: User) -> ZoneInfo:
    try:
        return ZoneInfo(user.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(get_settings().default_timezone)


def local_now(user: User) -> datetime:
    return datetime.now(tz(user))


def to_utc_naive(local_iso: str, user: User) -> datetime:
    try:
        dt = datetime.fromisoformat(local_iso)
    except ValueError as e:
        raise ReminderError("Vaqt formati noto'g'ri, kerak: YYYY-MM-DDTHH:MM") from e
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz(user))
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def create(db: Session, user: User, text: str, first_run_local: str, repeat: str = "none",
           interval_minutes: int | None = None, mode: str = "text") -> Reminder:
    if not text.strip():
        raise ReminderError("Eslatma matni bo'sh")
    if mode not in ("text", "agent"):
        raise ReminderError("mode text yoki agent bo'lishi kerak")
    if repeat == "interval":
        if not interval_minutes or interval_minutes < MIN_INTERVAL:
            raise ReminderError(f"Interval kamida {MIN_INTERVAL} daqiqa bo'lishi kerak")
        interval = interval_minutes
    elif repeat in REPEATS:
        interval = REPEATS[repeat]
    else:
        raise ReminderError("repeat: none, hourly, daily, weekly yoki interval")
    when = to_utc_naive(first_run_local, user)
    now = utcnow()
    if when < now - timedelta(minutes=1):
        if interval is None:
            raise ReminderError("Bu vaqt o'tib ketgan")
        while when < now:
            when += timedelta(minutes=interval)
    active = db.query(Reminder).filter(Reminder.user_id == user.id, Reminder.active).count()
    if active >= MAX_ACTIVE:
        raise ReminderError(f"Faol eslatmalar soni {MAX_ACTIVE} tadan oshmasin")
    r = Reminder(user_id=user.id, text=text.strip()[:2000], mode=mode,
                 next_run_at=when, interval_minutes=interval)
    db.add(r)
    db.commit()
    db.refresh(r)
    return r


def describe(r: Reminder, user: User) -> dict:
    local = r.next_run_at.replace(tzinfo=timezone.utc).astimezone(tz(user))
    repeat = {None: "bir marta", 60: "har soat", 1440: "har kuni", 10080: "har hafta"}.get(
        r.interval_minutes, f"har {r.interval_minutes} daqiqada")
    return {"id": r.id, "text": r.text, "mode": r.mode, "next_run": local.strftime("%Y-%m-%d %H:%M"),
            "repeat": repeat, "active": r.active}


async def fire(db: Session, r: Reminder) -> None:
    user = db.get(User, r.user_id)
    if user is None:
        r.active = False
        db.commit()
        return
    # schedule the next run first, so a failure below never makes it fire in a loop
    if r.interval_minutes:
        nxt = r.next_run_at + timedelta(minutes=r.interval_minutes)
        now = utcnow()
        while nxt <= now:
            nxt += timedelta(minutes=r.interval_minutes)
        r.next_run_at = nxt
    else:
        r.active = False
    db.commit()

    if r.mode == "text":
        await tg.send_rich(user.tg_id, f"[[checklist]] {r.text}")
        return

    try:
        taken = billing.charge(db, user, billing.COSTS["reminder_agent"], "reminder")
    except billing.InsufficientCredits:
        await tg.send_rich(user.tg_id, f"[[checklist]] {r.text}\n\n(Kredit tugagani uchun javob tayyorlanmadi.)")
        return
    when = local_now(user).strftime("%Y-%m-%d %H:%M, %A")
    try:
        task = f"Hozirgi vaqt (foydalanuvchi mintaqasi): {when}\n\nVazifa: {r.text}"
        if get_settings().anthropic_api_key:
            answer = await claude.complete(
                get_settings().model_lite, load_prompt("reminder_agent.txt"), task,
                max_tokens=4000, effort="low", tools=[claude.WEB_SEARCH_TOOL],
            )
        else:   # free model: no web search, so live data (rates, news) may be missing
            answer = await free.complete(load_prompt("reminder_agent.txt"), task)
    except Exception as e:  # noqa: BLE001 — any provider failure: refund and send the plain text
        log.exception("agent reminder %s failed: %s", r.id, e)
        billing.refund(db, user, taken, "reminder")
        answer = ""
    await tg.send_rich(user.tg_id, f"[[notes]] {answer or r.text}")


async def run_due(db: Session) -> int:
    due = (db.query(Reminder)
           .filter(Reminder.active, Reminder.next_run_at <= utcnow())
           .order_by(Reminder.next_run_at).limit(50).all())
    for r in due:
        try:
            await fire(db, r)
        except Exception:  # noqa: BLE001 — one broken reminder must not stop the others
            log.exception("reminder %s failed", r.id)
    return len(due)
