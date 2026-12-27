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

    async def fake_call(method, token=None, chat_id=None, text=None, **extra):
        sent.append((chat_id, text, extra))

    monkeypatch.setattr(tg, "call", fake_call)
    group_replies._last_reply.clear()

    client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 1, "message": gmsg("oddiy gap", chat=-1)})
    client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 2, "message": gmsg("Riko salom", chat=-1, is_bot=True)})
    assert sent == []

    r = client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 3, "message": gmsg("Riko salom", mid=9, chat=-2)})
    assert r.status_code == 200
    assert sent[0][0] == -2 and sent[0][2]["reply_parameters"]["message_id"] == 9
    assert len(sent) == 1 and sent[0][2]["parse_mode"] == "HTML" and "[[" not in sent[0][1]
    assert telegram.handle_group_mention  # exported for background tasks


def test_rich_text_uses_premium_emoji_with_fallback(monkeypatch):
    import asyncio

    from app.services import riko_emoji

    monkeypatch.setattr(riko_emoji, "ids", lambda: {})
    assert riko_emoji.rich("Salom <b> [[hello]]") == "Salom &lt;b&gt; 👋"
    monkeypatch.setattr(riko_emoji, "ids", lambda: {"hello": "5368324170671202286"})
    html = riko_emoji.rich("Salom [[hello]] [[nope]]")
    assert html == 'Salom <tg-emoji emoji-id="5368324170671202286">👋</tg-emoji> ✨'
    assert riko_emoji.plain(html) == "Salom 👋 ✨"

    calls = []

    async def fake_call(method, token=None, **p):
        calls.append(p["text"])
        if "tg-emoji" in p["text"]:
            raise tg.TelegramError("custom emoji not allowed")

    monkeypatch.setattr(tg, "call", fake_call)
    asyncio.run(tg.send_rich(1, "Salom [[hello]]"))
    assert calls == ['Salom <tg-emoji emoji-id="5368324170671202286">👋</tg-emoji>', "Salom 👋"]


def test_rule_replies_carry_emoji():
    rng = random.Random(3)
    text, mood = group_replies.pick_reply("Riko rahmat!", "Ali", rng)
    assert mood == "thanks" and "[[" in text


def test_replies_to_people_posting_as_channel_or_anonymous_admin(client, monkeypatch):
    sent = []

    async def fake_call(method, token=None, chat_id=None, text=None, **extra):
        sent.append((chat_id, text, extra))

    monkeypatch.setattr(tg, "call", fake_call)
    group_replies._last_reply.clear()

    as_channel = gmsg("Riko yordam berolasanmi bu masalada", mid=11, chat=-3, is_bot=True,
                      reply_to="someone")
    as_channel["from"] = {"id": 136817688, "first_name": "Channel", "is_bot": True, "username": "Channel_Bot"}
    as_channel["sender_chat"] = {"id": -1009, "type": "channel", "title": "Alisher | Blog"}
    assert group_replies.from_person(as_channel)
    assert group_replies.sender_name(as_channel) == "Alisher | Blog"
    client.post("/tg/hook-secret", headers=HOOK, json={"update_id": 10, "message": as_channel})
    assert len(sent) == 1 and sent[0][2]["reply_parameters"]["message_id"] == 11

    anon_admin = gmsg("Riko salom", mid=12, chat=-4, is_bot=True)
    anon_admin["sender_chat"] = {"id": -4, "type": "supergroup", "title": "Guruh"}
    assert group_replies.from_person(anon_admin) and group_replies.sender_name(anon_admin) == ""

    channel_post = dict(as_channel, is_automatic_forward=True)
    assert not group_replies.from_person(channel_post)


def test_ai_group_reply_gets_context_and_room_to_think(monkeypatch):
    import asyncio

    from app.llm import free
    seen = {}

    async def fake_complete(system, user_text, *, max_tokens=1500):
        seen.update(user=user_text, max_tokens=max_tokens)
        return "**CEFR** uchun har kuni 20 daqiqa o'qing."

    monkeypatch.setattr(free, "enabled", lambda: True)
    monkeypatch.setattr(free, "complete", fake_complete)
    out = asyncio.run(group_replies.answer("teacher sifatida yordam berasanmi", "Ali", "Albatta yordam beraman"))
    assert seen["max_tokens"] >= 2000 and "Albatta yordam beraman" in seen["user"]
    assert out.startswith("CEFR uchun") and "**" not in out

    async def empty(*a, **k):
        return ""
    monkeypatch.setattr(free, "complete", empty)
    assert asyncio.run(group_replies.answer("Riko salom", "Ali"))   # falls back to a fixed reply


def test_lexicon_is_large_and_well_formed():
    data = group_replies._rules()
    keys = [group_replies.normalize(k.lstrip("=")) for r in data["rules"] for k in r["keywords"]]
    assert len(set(keys)) >= 1000
    assert all(r["replies"] for r in data["rules"])


def test_spelling_variants_match_one_topic():
    for text in ["Riko qalaysan", "riko qalesan", "Riko tuzukmisan", "riko yaxshimisiz", "Рико как дела", "riko qalaaaysan?"]:
        assert [r["id"] for r in group_replies.matched_rules(text)] == ["qalay"], text


def test_every_topic_in_a_message_gets_an_answer_in_order():
    ids = [r["id"] for r in group_replies.matched_rules("Assalomu alaykum riko qalesan")]
    assert ids == ["salom", "qalay"]
    ids = [r["id"] for r in group_replies.matched_rules("Riko rahmat, xayr")]
    assert ids == ["rahmat", "xayr"]
    text, _ = group_replies.pick_reply("Assalomu alaykum riko qalesan", "Ali", random.Random(0))
    assert text.count("Ali") == 1          # the name is said once, not in every part


def test_longer_keyword_wins_and_weak_topics_step_back():
    assert [r["id"] for r in group_replies.matched_rules("Riko seni yaxshi ko'raman")] == ["sevgi"]
    assert [r["id"] for r in group_replies.matched_rules("Riko ha")] == ["ha"]                  # weak, alone
    assert [r["id"] for r in group_replies.matched_rules("Riko ha, rahmat")] == ["rahmat"]      # weak drops out
    assert [r["id"] for r in group_replies.matched_rules("Riko nima gaplar")] == ["nimagap"]
    assert [r["id"] for r in group_replies.matched_rules("Riko qayerliksan")] == ["qayerlik"]


def test_time_math_and_riddles():
    text, _ = group_replies.pick_reply("Riko soat necha", "Ali", random.Random(0))
    assert "Toshkentda hozir soat" in text and "{" not in text
    text, _ = group_replies.pick_reply("Riko 12*7 nechchi bo'ladi", "Ali", random.Random(0))
    assert text.startswith("Ali, 12*7 = 84") and "Kelishdik" not in text
    assert group_replies.arithmetic("o'qish yili 2024-2025") is None
    group_replies._riddles.clear()
    assert group_replies.matched_rules("Riko bilmadim", chat_id=9) == [] or \
        all(not r.get("riddle_answer") for r in group_replies.matched_rules("Riko bilmadim", chat_id=9))
    q, _ = group_replies.pick_reply("Riko topishmoq ayt", "Ali", random.Random(0), chat_id=9)
    assert q.startswith("Topishmoq:")
    answer = group_replies._riddles[9]
    text, _ = group_replies.pick_reply("Riko bilmadim", "Ali", random.Random(0), chat_id=9)
    assert answer in text and 9 not in group_replies._riddles


def test_a_reply_is_not_repeated_right_away():
    group_replies._recent.clear()
    seen = [group_replies.pick_reply("Riko rahmat", "Ali", random.Random(i))[0] for i in range(4)]
    assert len(set(seen)) == 4


def test_emoji_only_messages_have_a_mood():
    assert [r["id"] for r in group_replies.matched_rules("Riko 😭")] == ["xafa"]
    assert [r["id"] for r in group_replies.matched_rules("Riko😁")] == ["xursand"]
    assert [r["id"] for r in group_replies.matched_rules("Riko ❤️❤️")] == ["sevgi"]
    assert [r["id"] for r in group_replies.matched_rules("Riko mengayam kitob")] == ["kitob"]
    assert [r["id"] for r in group_replies.matched_rules("Riko nima gaplar 😁")] == ["nimagap", "xursand"]


def test_free_ai_moves_to_the_next_model_on_a_rate_limit(monkeypatch):
    import asyncio

    import httpx
    import openai

    from app.llm import free
    monkeypatch.setattr(free, "config", lambda: ("https://x/", "k", "main-model"))
    monkeypatch.setattr(free, "models", lambda: ["main-model", "lite-model"])
    free._cool_until.clear()
    calls = []

    class Fake:
        class chat:
            class completions:
                @staticmethod
                async def create(model, **kw):
                    calls.append(model)
                    if model == "main-model":
                        req = httpx.Request("POST", "https://x/")
                        raise openai.RateLimitError("429", response=httpx.Response(429, request=req), body=None)
                    msg = type("M", (), {"content": "salom"})
                    return type("R", (), {"choices": [type("C", (), {"message": msg})]})
    monkeypatch.setattr(free, "client", lambda timeout=60: Fake)
    assert asyncio.run(free.complete("s", "u", max_tokens=100)) == "salom"
    assert asyncio.run(free.complete("s", "u", max_tokens=100)) == "salom"
    assert calls == ["main-model", "lite-model", "lite-model"]   # the limited model rests
