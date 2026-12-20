import asyncio

from sqlalchemy import create_engine, inspect, text

from app.models import Project, User
from app.services import templates, tg, userbots


def test_specs_listed(client, auth):
    r = client.get("/api/projects/templates", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert {t["key"] for t in body["sites"]} == {"card", "menu", "portfolio"}
    assert body["bots"][0]["key"] == "business"


def test_site_template_escapes_and_edits(client, auth):
    data = {"name": "Gul <script>alert(1)</script>", "tagline": "Eng yangi gullar",
            "phone": "+998 90 123 45 67", "telegram": "@gulzor", "theme": "rose", "evil": "x",
            "items": [{"name": "Atirgul", "price": "15 000", "desc": "Qizil"}, {"name": ""}]}
    r = client.post("/api/projects/site-template", headers=auth, json={"template": "menu", "data": data})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["template"] == "menu" and "evil" not in p["data"] and len(p["data"]["items"]) == 1
    page = client.get(p["url"].replace("https://riko.test", "")).text
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert "Atirgul" in page and "tel:+998901234567" in page and "https://t.me/gulzor" in page

    r = client.put(f"/api/projects/{p['id']}/data", headers=auth,
                   json={"data": {**data, "name": "Gulzor", "items": [{"name": "Lola"}]}})
    assert r.status_code == 200 and r.json()["title"] == "Gulzor"
    assert "Atirgul" not in client.get(p["url"].replace("https://riko.test", "")).text


def test_site_template_validation(client, auth):
    r = client.post("/api/projects/site-template", headers=auth, json={"template": "menu", "data": {"name": "X"}})
    assert r.status_code == 400 and "Mahsulotlar" in r.json()["detail"]
    r = client.post("/api/projects/site-template", headers=auth, json={"template": "nope", "data": {}})
    assert r.status_code == 400


def test_faq_match_and_chunks():
    d = {"faq": [{"q": "Yetkazib berish bormi?", "a": "Ha, shahar bo'ylab bepul"}]}
    assert "bepul" in templates.match_faq(d, "yetkazib berish qanday?")
    assert templates.match_faq(d, "salom") is None
    parts = templates.chunks("\n".join(["<b>x</b>" * 50] * 30), limit=1000)
    assert all(len(p) <= 1000 and p.count("<b>") == p.count("</b>") for p in parts)


def test_template_bot_answers_without_ai(db, monkeypatch):
    sent = []

    async def fake_send(chat_id, text, token=None, **extra):
        sent.append((chat_id, text, token, extra))

    monkeypatch.setattr(tg, "send_message", fake_send)
    from app.deps import get_or_create_user  # noqa: PLC0415

    owner = get_or_create_user(db, {"id": 555})
    data = templates.clean("bot", "business", {
        "name": "Gulzor", "orders": True, "phone": "+99890",
        "items": [{"name": "Atirgul", "price": "15 000"}],
        "faq": [{"q": "Yetkazib berish bormi?", "a": "Ha, bepul"}]})
    from app.services import crypto  # noqa: PLC0415

    p = Project(user_id=owner.id, kind="bot", slug="botx", template="business", data=data,
                bot_username="gulzor_bot", bot_token_enc=crypto.encrypt("1:abc"), bot_secret="s")
    db.add(p)
    db.commit()
    credits = (owner.plan_credits, owner.extra_credits)

    def say(text, **m):
        upd = {"message": {"chat": {"id": 42}, "from": {"first_name": "Vali", "username": "vali"}, "text": text, **m}}
        asyncio.run(userbots.handle_update(db, p, upd))
        return sent[-1]

    assert "Gulzor" in say("/start")[1]
    assert "Atirgul" in say(templates.BTN_CATALOG)[1]
    assert "bepul" in say("yetkazib berish bormi")[1]
    assert say(templates.BTN_ORDER)[1] == templates.ORDER_PROMPT
    reply = say("Vali, +998901112233, 5 ta atirgul")
    to_owner = sent[-2]
    assert to_owner[0] == 555 and to_owner[2] is None and "5 ta atirgul" in to_owner[1] and "@vali" in to_owner[1]
    assert "qabul" in reply[1]
    db.refresh(owner)
    assert (owner.plan_credits, owner.extra_credits) == credits  # no per-reply charge


def test_migration_adds_columns(tmp_path, monkeypatch):
    eng = create_engine(f"sqlite:///{tmp_path}/old.db")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE projects (id INTEGER PRIMARY KEY, title VARCHAR(200))"))
    import app.db as dbm

    monkeypatch.setattr(dbm, "engine", eng)
    dbm._add_missing_columns()
    cols = {c["name"] for c in inspect(eng).get_columns("projects")}
    assert {"template", "data"} <= cols
    assert User  # imported for model registration
