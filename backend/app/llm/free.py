"""Free-tier AI through any OpenAI-compatible API (Google Gemini, Groq, OpenRouter...).

Used when there is no Anthropic key (it then powers the Lite chat tier and agent
reminders) and, whenever it is set, for short AI answers to mentions in groups.
Free tiers have tight rate limits; callers must treat errors as "no answer".
"""
import time

import openai

from ..config import get_settings

# models tried in turn when the main one hits its free-tier limit (429)
FALLBACKS = {
    "gemini": ["gemini-flash-lite-latest"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
}
COOLDOWN = 60                       # seconds a rate-limited model is left alone
_cool_until: dict[str, float] = {}
last_model = ""                     # the model that gave the last answer (for scripts.check_ai)

PRESETS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-flash-latest"),
    "groq": ("https://api.groq.com/openai/v1", "openai/gpt-oss-120b"),
    "openrouter": ("https://openrouter.ai/api/v1", "openai/gpt-oss-20b:free"),
}


def config() -> tuple[str, str, str] | None:
    """(base_url, api_key, model) or None when no free AI is configured."""
    s = get_settings()
    if not s.free_ai_api_key:
        return None
    base, model = PRESETS.get(s.free_ai_provider, ("", ""))
    base = s.free_ai_base_url or base
    model = s.free_ai_model or model
    if not base or not model:
        return None
    return base, s.free_ai_api_key, model


def enabled() -> bool:
    return config() is not None


def speed_params() -> dict:
    """Ask for less hidden "thinking" so answers start sooner (FREE_AI_REASONING, empty = provider default)."""
    s = get_settings()
    effort = s.free_ai_reasoning.strip()
    if effort and s.free_ai_provider in ("gemini", "groq") and not s.free_ai_base_url:
        return {"reasoning_effort": effort}
    return {}


def client(timeout: float = 60) -> openai.AsyncOpenAI:
    base, key, _ = config()
    return openai.AsyncOpenAI(base_url=base, api_key=key, timeout=timeout, max_retries=1)


def models() -> list[str]:
    s = get_settings()
    _, _, main = config()
    extra = [m.strip() for m in s.free_ai_fallback_models.split(",") if m.strip()]
    if not extra and not s.free_ai_base_url:
        extra = FALLBACKS.get(s.free_ai_provider, [])
    return list(dict.fromkeys([main, *extra]))


async def _ask(c, model: str, messages: list, max_tokens: int, extra: dict):
    try:
        return await c.chat.completions.create(model=model, max_tokens=max_tokens, messages=messages, **extra)
    except openai.BadRequestError:
        if not extra:
            raise
        return await c.chat.completions.create(model=model, max_tokens=max_tokens, messages=messages)


async def complete(system: str, user_text: str, *, max_tokens: int = 1500) -> str:
    """Ask the main model; on a rate limit (429) move to the next model and rest that one for a minute."""
    global last_model
    # long outputs (whole HTML pages) take minutes on free tiers
    c = client(timeout=60 if max_tokens <= 4000 else 600)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user_text}]
    extra = speed_params() if max_tokens <= 4000 else {}   # whole sites may need the thinking
    now = time.monotonic()
    ready = [m for m in models() if _cool_until.get(m, 0) <= now]
    if not ready:
        raise RuntimeError("all free AI models are rate limited, resting")
    error: Exception | None = None
    for i, model in enumerate(ready):
        try:
            r = await _ask(c, model, messages, max_tokens, extra)
        except (openai.RateLimitError, openai.NotFoundError) as e:
            _cool_until[model] = time.monotonic() + (COOLDOWN if isinstance(e, openai.RateLimitError) else 3600)
            error = e
            continue
        last_model = model
        return (r.choices[0].message.content or "").strip()
    raise error
