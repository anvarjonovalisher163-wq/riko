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
