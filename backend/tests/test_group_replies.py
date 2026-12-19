import random

from app.routers import telegram
from app.services import group_replies, tg

HOOK = {"X-Telegram-Bot-Api-Secret-Token": "hook-secret"}


def gmsg(text, mid=5, chat=-100, reply_to=None, is_bot=False):
    m = {"message_id": mid, "chat": {"id": chat, "type": "supergroup"},
         "from": {"id": 1, "first_name": "Ali", "is_bot": is_bot}, "text": text}
    if reply_to:
        m["reply_to_message"] = {"message_id": 1, "from": {"username": reply_to}}
    return m


def test_is_addressed():
    bot = "riko_test_bot"
    assert group_replies.is_addressed(gmsg("Riko, salom!"), bot)
    assert group_replies.is_addressed(gmsg("rikoga rahmat"), bot)
    assert group_replies.is_addressed(gmsg("Рико привет"), bot)
    assert group_replies.is_addressed(gmsg("qarang @Riko_Test_Bot"), bot)
    assert group_replies.is_addressed(gmsg("ha", reply_to="riko_test_bot"), bot)
    assert not group_replies.is_addressed(gmsg("bugun ob-havo zo'r"), bot)
    assert not group_replies.is_addressed(gmsg("ha", reply_to="someone"), bot)
    assert not group_replies.is_addressed(gmsg("amerikoliklar"), bot)


def test_pick_reply_uses_keywords_and_fallback():
    rng = random.Random(1)
    text, sticker = group_replies.pick_reply("Riko rahmat!", "Ali", rng)
    assert sticker == "thanks"
    text, sticker = group_replies.pick_reply("Riko, assalomu alaykum", "Ali", rng)
    assert sticker == "hello" and "{name}" not in text
    text, sticker = group_replies.pick_reply("Riko ???", "", rng)
    assert sticker == "thinking"


def test_cooldown():
    assert group_replies.allow(42, now=1000.0)
    assert not group_replies.allow(42, now=1003.0)
    assert group_replies.allow(42, now=1010.0)


def test_webhook_replies_in_group_only_when_addressed(client, monkeypatch):
    sent = []

    async def fake_send(chat_id, text, token=None, **extra):
        sent.append((chat_id, text, extra))

    async def fake_sticker(chat_id, mood, **extra):
        sent.append((chat_id, f"sticker:{mood}", extra))

    monkeypatch.setattr(tg, "send_message", fake_send)
    monkeypatch.setattr(tg, "send_sticker", fake_sticker)
    group_replies._last_reply.clear()

    client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 1, "message": gmsg("oddiy gap", chat=-1)})
    client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 2, "message": gmsg("Riko salom", chat=-1, is_bot=True)})
    assert sent == []

    r = client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 3, "message": gmsg("Riko salom", mid=9, chat=-2)})
    assert r.status_code == 200
    assert sent[0][0] == -2 and sent[0][2]["reply_parameters"]["message_id"] == 9
    assert sent[1][1] == "sticker:hello"
    assert telegram.handle_group_mention  # exported for background tasks
