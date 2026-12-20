"""Free-tier AI through any OpenAI-compatible API (Google Gemini, Groq, OpenRouter...).

Used when there is no Anthropic key (it then powers the Lite chat tier and agent
reminders) and, whenever it is set, for short AI answers to mentions in groups.
Free tiers have tight rate limits; callers must treat errors as "no answer".
"""
import openai

from ..config import get_settings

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


async def complete(system: str, user_text: str, *, max_tokens: int = 1500) -> str:
    _, _, model = config()
    # long outputs (whole HTML pages) take minutes on free tiers
    c = client(timeout=60 if max_tokens <= 4000 else 600)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user_text}]
    extra = speed_params() if max_tokens <= 4000 else {}   # whole sites may need the thinking
    try:
        r = await c.chat.completions.create(model=model, max_tokens=max_tokens, messages=messages, **extra)
    except openai.BadRequestError:
        if not extra:
            raise
        r = await c.chat.completions.create(model=model, max_tokens=max_tokens, messages=messages)
    return (r.choices[0].message.content or "").strip()
