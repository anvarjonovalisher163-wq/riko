import asyncio
from datetime import timedelta

import pytest

from app.deps import get_or_create_user
from app.models import Project, Reminder, utcnow
from app.services import reminders, tg


def test_reminder_local_time_to_utc(db):
    u = get_or_create_user(db, {"id": 10})          # Asia/Tashkent, UTC+5
    tomorrow = (reminders.local_now(u) + timedelta(days=1)).strftime("%Y-%m-%d")
    r = reminders.create(db, u, "Dori ich", f"{tomorrow}T09:00", "none")
    assert r.next_run_at.strftime("%H:%M") == "04:00" and r.interval_minutes is None


def test_reminder_validation(db):
    u = get_or_create_user(db, {"id": 11})
    with pytest.raises(reminders.ReminderError):
        reminders.create(db, u, "x", "2020-01-01T09:00", "none")          # past one-off
    with pytest.raises(reminders.ReminderError):
        reminders.create(db, u, "x", "2030-01-01T09:00", "interval", 5)   # too frequent
    r = reminders.create(db, u, "Suv ich", "2020-01-01T09:00", "daily")   # past daily rolls forward
    assert r.next_run_at > utcnow()


def test_fire_text_reminder_reschedules(db, monkeypatch):
    sent = []

    async def fake_send(chat_id, text, **kw):
        sent.append((chat_id, text))

    monkeypatch.setattr(tg, "send_rich", fake_send)
    u = get_or_create_user(db, {"id": 12})
    r = Reminder(user_id=u.id, text="Suv ich", next_run_at=utcnow() - timedelta(minutes=1), interval_minutes=120)
    once = Reminder(user_id=u.id, text="Dori", next_run_at=utcnow() - timedelta(minutes=1))
    db.add_all([r, once])
    db.commit()
    assert asyncio.run(reminders.run_due(db)) == 2
    assert sorted(t for _, t in sent) == ["[[checklist]] Dori", "[[checklist]] Suv ich"]
    assert r.active and r.next_run_at > utcnow() and not once.active


def test_site_served_sandboxed_and_paused_after_plan(client, db):
    u = get_or_create_user(db, {"id": 20})
    p = Project(user_id=u.id, kind="site", title="T", slug="abc123",
                html="<!DOCTYPE html><html><body><h1>Hi</h1></body></html>")
    db.add(p)
    db.commit()
    r = client.get("/s/abc123")
    assert r.status_code == 200 and "<h1>Hi</h1>" in r.text and "Riko bilan yasalgan" in r.text
    assert r.headers["content-security-policy"].startswith("sandbox")
    u.plan_until = utcnow() - timedelta(seconds=1)
    db.commit()
    assert "vaqtincha" in client.get("/s/abc123").text
    assert client.get("/s/nope").status_code == 404


def test_webhooks_require_secret(client):
    assert client.post("/tg/wrong", json={}).status_code == 403
    assert client.post("/tg/hook-secret", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "x"}).status_code == 403
    assert client.post("/tg/hook-secret", json={"update_id": 1},
                       headers={"X-Telegram-Bot-Api-Secret-Token": "hook-secret"}).status_code == 200
    assert client.post("/ub/1", json={}).status_code == 403
