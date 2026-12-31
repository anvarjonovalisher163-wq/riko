import pytest
import asyncio

from app.models import GroupComment, GroupThread
from app.services import giveaways, tg

GROUP, CHANNEL, ADMIN = -1001, -1002, 900


class FakeTG:
    """Telegram stand-in: who is subscribed, who is admin, which messages were deleted."""

    def __init__(self, subscribed=(), deleted=(), channel_admin=True):
        self.subscribed, self.deleted, self.channel_admin = set(subscribed), set(deleted), channel_admin
        self.sent = []

    async def call(self, method, token=None, **p):
        if method == "getChat":
            return {"id": p["chat_id"], "username": ""}
        if method == "getChatAdministrators":
            return [{"user": {"id": ADMIN}}]
        if method == "getChatMember":
            if p["chat_id"] == GROUP:
                return {"status": "administrator" if p["user_id"] == ADMIN else "member"}
            if not self.channel_admin:
                raise tg.TelegramError("Bad Request: member list is inaccessible")
            return {"status": "member" if p["user_id"] in self.subscribed else "left"}
        if method == "sendMessage":
            reply = (p.get("reply_parameters") or {}).get("message_id")
            if reply in self.deleted and not p["reply_parameters"]["allow_sending_without_reply"]:
                raise tg.TelegramError("Bad Request: message to be replied not found")
            self.sent.append((p["chat_id"], reply, p["text"]))
            return {"message_id": 1}
        raise AssertionError(method)


def post(mid=10, text="Kitob o'yini! Shart: sevimli kitobingizni yozing #konkurs"):
    return {"message_id": mid, "chat": {"id": GROUP, "type": "supergroup"}, "is_automatic_forward": True,
            "sender_chat": {"id": CHANNEL, "type": "channel", "title": "Blog"}, "text": text}


def comment(mid, uid, text="Alkimyogar", root=10, name=None):
    return {"message_id": mid, "chat": {"id": GROUP, "type": "supergroup"}, "message_thread_id": root,
            "from": {"id": uid, "first_name": name or f"U{uid}", "is_bot": False}, "text": text}


@pytest.fixture(autouse=True)
def fresh_member_cache():
    giveaways._member_cache.clear()


def run(db, fake, monkeypatch, msg):
    monkeypatch.setattr(tg, "call", fake.call)
    return asyncio.run(giveaways.handle(db, msg))


def test_tagged_post_counts_from_the_first_comment(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    for mid, uid in ((11, 1), (12, 2), (13, 3)):
        run(db, fake, monkeypatch, comment(mid, uid))
    t = db.query(GroupThread).one()
    assert t.giveaway and t.channel_id == CHANNEL
    assert [c.message_id for c in giveaways.tally(db, t, set()).eligible] == [11, 12, 13]


def test_untagged_post_is_kept_so_a_late_konkurs_still_starts_at_comment_one(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post(text="Oddiy post"))
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, 2))
    assert not db.query(GroupThread).one().giveaway
    assert run(db, fake, monkeypatch, comment(13, ADMIN, "/konkurs"))
    assert db.query(GroupThread).one().giveaway
    assert "hozir 2 ta izoh" in fake.sent[-1][2]


def test_two_comments_disqualify_and_admins_channels_bots_do_not_count(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, 2))
    run(db, fake, monkeypatch, comment(13, 1, "yana bir kitob"))         # second time: out
    run(db, fake, monkeypatch, comment(14, ADMIN, "Omad!"))              # admin
    bot = comment(15, 77)
    bot["from"]["is_bot"] = True
    run(db, fake, monkeypatch, bot)
    as_channel = comment(16, 136817688)
    as_channel["sender_chat"] = {"id": -1009, "type": "channel", "title": "Boshqa kanal"}
    run(db, fake, monkeypatch, as_channel)
    own_channel = comment(17, 136817688)
    own_channel["sender_chat"] = {"id": CHANNEL, "type": "channel"}
    run(db, fake, monkeypatch, own_channel)
    t = giveaways.tally(db, db.query(GroupThread).one(), {ADMIN})
    assert [c.sender_id for c in t.eligible] == [2]
    assert (t.doubled, t.channels, t.admins) == (1, 1, 1)
    assert db.query(GroupComment).count() == 5   # bot and own-channel messages are not stored


def test_replies_inside_the_thread_count_as_comments(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    reply = comment(12, 2)
    del reply["message_thread_id"]
    reply["reply_to_message"] = {"message_id": 11}
    run(db, fake, monkeypatch, reply)
    assert db.query(GroupComment).filter_by(message_id=12).one().root_id == 10


def test_golib_replies_to_a_subscribed_winner_and_skips_the_rest(db, monkeypatch):
    fake = FakeTG(subscribed={3})
    run(db, fake, monkeypatch, post())
    for mid, uid in ((11, 1), (12, 2), (13, 3)):
        run(db, fake, monkeypatch, comment(mid, uid))
    run(db, fake, monkeypatch, comment(20, ADMIN, "/golib"))
    winner = [s for s in fake.sent if "G'olib" in s[2]]
    assert len(winner) == 1 and winner[0][1] == 13 and "№3" in winner[0][2]
    assert "Ishtirokchilar: 3" in winner[0][2]
    assert db.query(GroupThread).one().winners == [13]
    # a second draw never picks the same person again
    run(db, fake, monkeypatch, comment(21, ADMIN, "/golib"))
    assert "G'olib topilmadi" in fake.sent[-1][2]


def test_golib_skips_a_deleted_comment(db, monkeypatch):
    fake = FakeTG(subscribed={1, 2}, deleted={11})
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, 2))
    run(db, fake, monkeypatch, comment(20, ADMIN, "/golib"))
    assert any(s[1] == 12 and "G'olib" in s[2] for s in fake.sent)


def test_raqam_finds_the_numbered_comment(db, monkeypatch):
    fake = FakeTG(subscribed={2})
    run(db, fake, monkeypatch, post())
    for mid, uid in ((11, 1), (12, 2), (13, 3)):
        run(db, fake, monkeypatch, comment(mid, uid))
    run(db, fake, monkeypatch, comment(20, ADMIN, "/raqam 2"))
    assert fake.sent[-1][1] == 12 and "№2" in fake.sent[-1][2]
    run(db, fake, monkeypatch, comment(21, ADMIN, "/raqam 3"))
    assert "obuna emas" in fake.sent[-1][2]
    run(db, fake, monkeypatch, comment(22, ADMIN, "/raqam 9"))
    assert "1 dan 3 gacha" in fake.sent[-1][2]


def test_only_admins_run_commands_and_riko_must_be_channel_admin(db, monkeypatch):
    fake = FakeTG(channel_admin=False)
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, 2, "/golib"))
    assert fake.sent == []
    run(db, fake, monkeypatch, comment(13, ADMIN, "/golib"))
    assert "kanalda ham admin" in fake.sent[-1][2]


def test_stop_freezes_the_list(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, ADMIN, "/stop"))
    run(db, fake, monkeypatch, comment(13, 2))
    t = giveaways.tally(db, db.query(GroupThread).one(), {ADMIN})
    assert [c.sender_id for c in t.eligible] == [1]


def test_royxat_goes_to_the_admin_privately(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1, name="Aziz"))
    run(db, fake, monkeypatch, comment(12, ADMIN, "/royxat"))
    assert any(s[0] == ADMIN and "№1. <a href=" in s[2] and "Aziz</a>" in s[2] for s in fake.sent)


def test_purge_drops_old_ordinary_threads_and_keeps_giveaways_longer(db, monkeypatch):
    from datetime import timedelta

    from app.models import utcnow
    fake = FakeTG()
    run(db, fake, monkeypatch, post(10, "Oddiy"))
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, post(20))
    run(db, fake, monkeypatch, comment(21, 1, root=20))
    for t in db.query(GroupThread).all():
        t.created_at = utcnow() - timedelta(days=20)
    db.commit()
    giveaways.purge(db)
    assert [t.root_id for t in db.query(GroupThread).all()] == [20]
    assert [c.message_id for c in db.query(GroupComment).all()] == [21]


def test_webhook_records_comments_without_answering_them(client, monkeypatch, db):
    fake = FakeTG()
    monkeypatch.setattr(tg, "call", fake.call)
    hook = {"X-Telegram-Bot-Api-Secret-Token": "hook-secret"}
    client.post("/tg/hook-secret", headers=hook, json={"update_id": 1, "message": post()})
    client.post("/tg/hook-secret", headers=hook, json={"update_id": 2, "message": comment(11, 1)})
    assert fake.sent == []
    assert db.query(GroupComment).count() == 1


def react(mid, uid, *emoji):
    return {"chat": {"id": GROUP, "type": "supergroup"}, "message_id": mid, "date": 0,
            "user": {"id": uid, "first_name": f"R{uid}", "is_bot": False},
            "old_reaction": [], "new_reaction": [{"type": "emoji", "emoji": e} for e in emoji]}


def setup_reactions(db, fake, monkeypatch):
    run(db, fake, monkeypatch, post())
    for mid, uid in ((11, 1), (12, 2), (13, 3)):
        run(db, fake, monkeypatch, comment(mid, uid))
    for upd in (react(11, 50, "❤", "🔥", "👍"), react(11, 51, "👍"),  # 11: four (one person's three count as three)
                react(12, 50, "❤"), react(12, 51, "❤"), react(12, 52, "❤"),   # 12: three
                react(12, 2, "❤", "🔥"),                                  # own comment: ignored
                react(13, 50, "❤"), react(13, 50)):                      # 13: reaction taken back
        giveaways.record_reaction(db, upd)


def test_every_reaction_counts_except_own_comment_and_unsubscribed(db, monkeypatch):
    fake = FakeTG(subscribed={1, 2, 3, 50, 51})   # 52 is not subscribed
    setup_reactions(db, fake, monkeypatch)
    t = db.query(GroupThread).one()
    scores = asyncio.run(giveaways.reaction_scores(db, t, giveaways.tally(db, t, {ADMIN})))
    assert [(c.message_id, n) for c, n in scores] == [(11, 4), (12, 2), (13, 0)]


def test_reaction_tie_goes_to_the_earlier_comment(db, monkeypatch):
    fake = FakeTG(subscribed={50, 51})
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(12, 2))
    giveaways.record_reaction(db, react(12, 50, "❤"))
    giveaways.record_reaction(db, react(11, 51, "❤"))
    t = db.query(GroupThread).one()
    scores = asyncio.run(giveaways.reaction_scores(db, t, giveaways.tally(db, t, set())))
    assert [c.message_id for c, _ in scores] == [11, 12]


def test_top_and_golib_reaksiya(db, monkeypatch):
    fake = FakeTG(subscribed={1, 2, 3, 50, 51, 52})
    setup_reactions(db, fake, monkeypatch)
    run(db, fake, monkeypatch, comment(20, ADMIN, "/top"))
    top = fake.sent[-1][2]
    assert top.index("№1") < top.index("№2") and "4 ta" in top and "№3" not in top
    run(db, fake, monkeypatch, comment(21, ADMIN, "/golib reaksiya"))
    assert fake.sent[-1][1] == 11 and "4 ta reaksiya" in fake.sent[-1][2]
    run(db, fake, monkeypatch, comment(22, ADMIN, "/golib reaksiya"))   # next best, never the same twice
    assert fake.sent[-1][1] == 12


def test_reactions_outside_comment_threads_are_ignored(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    assert not giveaways.record_reaction(db, react(10, 50, "❤"))    # the post itself
    assert not giveaways.record_reaction(db, react(999, 50, "❤"))   # unknown message


def test_webhook_takes_reaction_updates(client, monkeypatch, db):
    fake = FakeTG()
    monkeypatch.setattr(tg, "call", fake.call)
    hook = {"X-Telegram-Bot-Api-Secret-Token": "hook-secret"}
    client.post("/tg/hook-secret", headers=hook, json={"update_id": 1, "message": post()})
    client.post("/tg/hook-secret", headers=hook, json={"update_id": 2, "message": comment(11, 1)})
    client.post("/tg/hook-secret", headers=hook, json={"update_id": 3, "message_reaction": react(11, 50, "❤")})
    from app.models import CommentReaction
    assert db.query(CommentReaction).count() == 1


def test_anyone_can_ask_for_the_rules(db, monkeypatch):
    giveaways._rules_sent.clear()
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    assert run(db, fake, monkeypatch, comment(11, 1, "/qoidalar"))
    assert fake.sent[-1][1] == 11 and "Konkurs qoidalari" in fake.sent[-1][2]
    run(db, fake, monkeypatch, comment(12, 2, "/qoidalar"))          # within a minute: no repeat
    assert len(fake.sent) == 1
    giveaways._rules_sent.clear()
    assert run(db, fake, monkeypatch, comment(13, 3, "Riko, qoidalar qanaqa?"))
    assert "Konkurs qoidalari" in fake.sent[-1][2]
    assert not run(db, fake, monkeypatch, comment(14, 4, "qoidalarni o'qidim"))   # not addressed to Riko
    giveaways._rules_sent.clear()
    assert run(db, fake, monkeypatch, comment(15, 5, "Riko konkurs shartlari qanday"))
    assert "Konkurs qoidalari" in fake.sent[-1][2]
    # asking does not make anyone a participant
    assert db.query(GroupComment).filter(GroupComment.message_id.in_([11, 12, 13])).count() == 0


def test_talking_to_riko_is_not_an_entry(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    run(db, fake, monkeypatch, comment(11, 1, "Riko"))
    run(db, fake, monkeypatch, comment(12, 1, "@riko_test_bot salom"))
    to_riko = comment(13, 1, "Ha malades")
    to_riko["reply_to_message"] = {"message_id": 99, "from": {"username": "riko_test_bot"}}
    run(db, fake, monkeypatch, to_riko)
    run(db, fake, monkeypatch, comment(14, 1, "Alkimyogar"))      # the real entry
    t = giveaways.tally(db, db.query(GroupThread).one(), set())
    assert [c.message_id for c in t.eligible] == [14] and t.doubled == 0


def test_a_screenshot_or_an_album_is_one_entry(db, monkeypatch):
    fake = FakeTG(subscribed={1, 2})
    run(db, fake, monkeypatch, post())
    for mid in (11, 12, 13):                     # three screenshots sent as one album
        m = comment(mid, 1)
        del m["text"]
        m.update(photo=[{"file_id": f"p{mid}", "width": 1, "height": 1}], media_group_id="777")
        run(db, fake, monkeypatch, m)
    single = comment(14, 2)
    del single["text"]
    single["photo"] = [{"file_id": "s", "width": 1, "height": 1}]
    run(db, fake, monkeypatch, single)
    t = giveaways.tally(db, db.query(GroupThread).one(), set())
    assert [c.message_id for c in t.eligible] == [11, 14] and t.doubled == 0
    run(db, fake, monkeypatch, comment(15, 1, "yana"))   # writing again after the album still counts as twice
    t = giveaways.tally(db, db.query(GroupThread).one(), set())
    assert [c.message_id for c in t.eligible] == [14] and t.doubled == 1


def test_ishtirokchilar_posts_the_list_in_the_comments(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())
    for i in range(300):
        run(db, fake, monkeypatch, comment(100 + i, 1000 + i, name=f"Ishtirokchi raqam {i}"))
    run(db, fake, monkeypatch, comment(999, ADMIN, "/ishtirokchilar"))
    public = [x for x in fake.sent if x[0] == GROUP]
    import re
    assert len(public) == 8 and all(len(re.sub(r"<[^>]+>", "", x[2])) <= 4096 for x in public)
    assert all(x[2].count("<a ") == x[2].count("</a>") <= 40 for x in public)   # no link cut in half
    text = "".join(x[2] for x in public)
    assert "(300 kishi)" in text and "Ishtirokchi raqam 0</a>" in text and "№300." in text
    run(db, fake, monkeypatch, comment(1000, 5, "/ishtirokchilar"))   # not an admin: nothing
    assert len([x for x in fake.sent if x[0] == GROUP]) == len(public)


def test_list_names_link_to_their_comments(db, monkeypatch):
    fake = FakeTG()
    p = post()
    p["forward_origin"] = {"type": "channel", "chat": {"id": CHANNEL, "username": "alisher_blog"}, "message_id": 555}
    run(db, fake, monkeypatch, p)
    run(db, fake, monkeypatch, comment(11, 1, name="Aziz <b>"))
    run(db, fake, monkeypatch, comment(20, ADMIN, "/ishtirokchilar"))
    text = fake.sent[-1][2]
    assert '№1. <a href="https://t.me/alisher_blog/555?comment=11">Aziz &lt;b&gt;</a>' in text


def test_old_threads_learn_the_post_id_or_fall_back_to_a_group_link(db, monkeypatch):
    fake = FakeTG()
    run(db, fake, monkeypatch, post())                       # no forward_origin: post id unknown
    run(db, fake, monkeypatch, comment(11, 1))
    run(db, fake, monkeypatch, comment(20, ADMIN, "/ishtirokchilar"))
    assert 'href="https://t.me/c/1/11?thread=10"' in fake.sent[-1][2]   # -1001 -> c/1
    later = comment(12, 2)
    later["reply_to_message"] = {"message_id": 10, "is_automatic_forward": True,
                                 "forward_origin": {"type": "channel", "chat": {"id": CHANNEL}, "message_id": 77}}
    run(db, fake, monkeypatch, later)
    run(db, fake, monkeypatch, comment(21, ADMIN, "/ishtirokchilar"))
    assert 'href="https://t.me/c/2/77?comment=11"' in fake.sent[-1][2]     # private channel -1002 -> c/2


def test_a_rejected_html_message_is_resent_as_plain_text(db, monkeypatch):
    fake = FakeTG()
    real = fake.call

    async def picky(method, token=None, **p):
        if method == "sendMessage" and p.get("parse_mode") == "HTML":
            raise tg.TelegramError("Bad Request: can't parse entities")
        return await real(method, token, **p)
    monkeypatch.setattr(tg, "call", picky)
    assert asyncio.run(giveaways.say(GROUP, 5, '№1. <a href="https://t.me/x/1">Aziz &amp; Co</a>'))
    assert fake.sent[-1][2] == "№1. Aziz & Co"


def test_flood_limit_is_waited_out_and_answers_are_cached(monkeypatch):
    giveaways._member_cache.clear()
    calls = []

    async def flaky(method, token=None, **p):
        calls.append(method)
        if len(calls) == 1:
            raise tg.TelegramError("Too Many Requests: retry after 0")
        return {"status": "member"}

    async def no_sleep(_):
        return None
    monkeypatch.setattr(tg, "call", flaky)
    monkeypatch.setattr(giveaways.asyncio, "sleep", no_sleep)
    assert asyncio.run(giveaways.is_subscribed(CHANNEL, 77))
    assert asyncio.run(giveaways.is_subscribed(CHANNEL, 77))
    assert calls == ["getChatMember", "getChatMember"]          # one retry, then the cache


def test_member_not_found_means_not_subscribed(monkeypatch):
    async def gone(method, token=None, **p):
        raise tg.TelegramError("Bad Request: member not found")
    monkeypatch.setattr(tg, "call", gone)
    assert asyncio.run(giveaways.is_subscribed(CHANNEL, 78)) is False
