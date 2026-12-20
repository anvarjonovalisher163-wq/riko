"""Anthropic client helpers shared by chat, sites, reminders and user bots."""
import anthropic

from ..config import get_settings

_client: anthropic.AsyncAnthropic | None = None

FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that accept the server-side refusal fallback
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-opus-5", "claude-fable-5-2",
                    "claude-fable-5-1"}


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=get_settings().anthropic_api_key or None)
    return _client


def extra_params(model_id: str, effort: str | None) -> dict:
    """Per-model request options: effort and, where supported, refusal fallback."""
    params: dict = {}
    if effort:
        params["output_config"] = {"effort": effort}
    if model_id in _FALLBACK_MODELS:
        params["betas"] = [FALLBACK_BETA]
        params["fallbacks"] = "default"
    return params


def text_of(message) -> str:
    return "".join(b.text for b in message.content if getattr(b, "type", "") == "text")


async def complete(model_id: str, system: str, user_text: str, *, max_tokens: int = 4000,
                   effort: str | None = "low", tools: list | None = None) -> str:
    """One-shot request (streamed, so long outputs don't hit HTTP timeouts).

    Without an Anthropic key this falls back to the free model, so sites, user bots
    and agent reminders keep working (no server tools such as web search there).
    """
    if not get_settings().anthropic_api_key:
        from . import free
        if free.enabled():
            return await free.complete(system, user_text, max_tokens=min(max_tokens, 32000))
    kwargs = dict(
        model=model_id,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user_text}],
        **extra_params(model_id, effort),
    )
    if tools:
        kwargs["tools"] = tools
    async with client().beta.messages.stream(**kwargs) as stream:
        final = await stream.get_final_message()
    if final.stop_reason == "refusal":
        raise RefusedError()
    return text_of(final)


class RefusedError(RuntimeError):
    pass


WEB_SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search", "max_uses": 3}
