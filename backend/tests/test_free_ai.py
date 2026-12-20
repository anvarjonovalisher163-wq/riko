import asyncio

from app.config import get_settings
from app.llm import free, registry
from app.services import group_replies


def settings_with(monkeypatch, **kw):
    s = get_settings()
    for k, v in kw.items():
        monkeypatch.setattr(s, k, v)
    return s


def test_free_model_becomes_lite_without_anthropic_key(monkeypatch):
    settings_with(monkeypatch, anthropic_api_key="", free_ai_api_key="k", free_ai_provider="groq", free_ai_model="")
    models = registry.all_models()
    assert [m.key for m in models] == ["lite"]
    assert models[0].provider == "free" and models[0].model_id == free.PRESETS["groq"][1]
    assert free.config()[0] == free.PRESETS["groq"][0]


def test_claude_tiers_stay_when_key_present(monkeypatch):
    settings_with(monkeypatch, anthropic_api_key="x", free_ai_api_key="k")
    assert [m.key for m in registry.all_models()][:1] == ["lite"]
    assert registry.all_models()[0].provider == "anthropic"


def test_custom_provider_needs_base_url(monkeypatch):
    settings_with(monkeypatch, free_ai_api_key="k", free_ai_provider="custom", free_ai_base_url="", free_ai_model="m")
    assert not free.enabled()


def test_group_answer_uses_ai_and_falls_back(monkeypatch):
    settings_with(monkeypatch, free_ai_api_key="k", free_ai_provider="gemini", group_ai_replies=True)

    async def ok(system, text, max_tokens=0):
        return "AI javobi"

    monkeypatch.setattr(free, "complete", ok)
    assert asyncio.run(group_replies.answer("Riko rahmat", "Ali")) == ("AI javobi", "thanks")

    async def boom(*a, **k):
        raise RuntimeError("429")

    monkeypatch.setattr(free, "complete", boom)
    text, sticker = asyncio.run(group_replies.answer("Riko rahmat", "Ali"))
    assert sticker == "thanks" and text != "AI javobi"


def test_no_ai_key_gives_clear_message(db, monkeypatch):
    from app.deps import get_or_create_user
    from app.llm import agent
    from app.models import Dialog
    settings_with(monkeypatch, anthropic_api_key="", free_ai_api_key="")
    u = get_or_create_user(db, {"id": 5, "first_name": "A"})
    d = Dialog(user_id=u.id, title="t")
    db.add(d)
    db.commit()
    text, _ = asyncio.run(agent.run_turn_collect(db, u, d, "salom"))
    assert "AI hali ulanmagan" in text


def test_one_shot_calls_fall_back_to_free(monkeypatch):
    from app.llm import claude
    settings_with(monkeypatch, anthropic_api_key="", free_ai_api_key="k", free_ai_provider="gemini")
    seen = {}

    async def fake(system, text, max_tokens=0):
        seen.update(system=system, max_tokens=max_tokens)
        return "<html>ok</html>"

    monkeypatch.setattr(free, "complete", fake)
    out = asyncio.run(claude.complete("m", "SITE PROMPT", "gul do'koni", max_tokens=64000, tools=[{}]))
    assert out == "<html>ok</html>" and seen == {"system": "SITE PROMPT", "max_tokens": 32000}
