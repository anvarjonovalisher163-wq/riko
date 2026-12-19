"""Chat model tiers shown in the picker."""
from dataclasses import dataclass

from ..config import get_settings
from . import free


@dataclass(frozen=True)
class ChatModel:
    key: str            # lite | gpt | pro | max
    provider: str       # anthropic | openai | free
    model_id: str
    label: str
    tagline: str
    cost_key: str
    effort: str | None = None   # Claude output_config.effort


def all_models() -> list[ChatModel]:
    s = get_settings()
    if not s.anthropic_api_key and free.enabled():
        # no paid Claude key: the free model becomes Riko Lite, the only chat tier
        return [ChatModel("lite", "free", free.config()[2], "Riko Lite", "Tez, kundalik ishlar uchun", "chat_lite")]
    models = [
        ChatModel("lite", "anthropic", s.model_lite, "Riko Lite", "Tez, kundalik ishlar uchun",
                  "chat_lite", "low"),
        ChatModel("pro", "anthropic", s.model_pro, "Riko Pro", "Murakkab vazifalar uchun",
                  "chat_pro", "medium"),
        ChatModel("max", "anthropic", s.model_max, "Riko Max", "Eng kuchli fikrlash",
                  "chat_max", "high"),
    ]
    if s.openai_chat_model and s.openai_api_key:
        models.insert(1, ChatModel("gpt", "openai", s.openai_chat_model, s.openai_chat_label,
                                   "Muqobil model", "chat_gpt"))
    return models


def get_model(key: str) -> ChatModel:
    for m in all_models():
        if m.key == key:
            return m
    return all_models()[0]
