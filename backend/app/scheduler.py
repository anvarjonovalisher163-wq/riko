"""Background jobs: due reminders and finished videos.

Run the app as ONE process (uvicorn without --workers), otherwise every
worker would fire the same reminders.
"""
import logging
from datetime import timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from . import billing
from .db import SessionLocal
from .models import Generation, User, utcnow
from .services import giveaways, reminders, tg, videogen

log = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()
VIDEO_TIMEOUT = timedelta(minutes=30)


async def reminders_job() -> None:
    db = SessionLocal()
    try:
        await reminders.run_due(db)
    finally:
        db.close()


async def videos_job() -> None:
    db = SessionLocal()
    try:
        pending = db.query(Generation).filter(Generation.kind == "video",
                                              Generation.status == "pending").limit(20).all()
        for g in pending:
            user = db.get(User, g.user_id)
            try:
                status, value = await videogen.poll(g.provider_job_id)
            except Exception as e:  # noqa: BLE001 — retry on the next tick
                log.warning("video %s poll failed: %s", g.id, e)
                status, value = "pending", ""
            if status == "pending" and utcnow() - g.created_at > VIDEO_TIMEOUT:
                status, value = "failed", "timeout"
            if status == "pending":
                continue
            g.status = status
            if status == "done":
                g.url = value
                db.commit()
                if user:
                    billing.mark_quest(db, user, "video")
                    try:
                        await tg.call("sendVideo", chat_id=user.tg_id, video=value, caption="🎬 Videongiz tayyor")
                    except tg.TelegramError as e:
                        log.warning("sendVideo failed: %s", e)
            else:
                g.error = value[:500]
                db.commit()
                if user:
                    billing.refund(db, user, (g.charged_plan, g.charged_extra), "video")
                    await tg.send_message(user.tg_id, "Video yaratilmadi, kreditlar qaytarildi.")
    finally:
        db.close()


async def purge_job() -> None:
    db = SessionLocal()
    try:
        giveaways.purge(db)
    finally:
        db.close()


def start() -> None:
    scheduler.add_job(purge_job, "interval", hours=6, id="purge-comments", max_instances=1, coalesce=True)
    scheduler.add_job(reminders_job, "interval", seconds=30, id="reminders", max_instances=1, coalesce=True)
    scheduler.add_job(videos_job, "interval", seconds=20, id="videos", max_instances=1, coalesce=True)
    scheduler.start()


def stop() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
