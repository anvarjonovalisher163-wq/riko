"""Which features this server can actually run, from the keys it has.

The mini app marks the rest "Tez kunda" (coming soon); they light up by
themselves once the key is added to .env and the service restarts.
"""
from .config import get_settings

NOT_READY = ("🛠 Riko hali to'liq ishga tushgani yo'q: hozir sozlash ishlari ketyapti. "
             "Tez orada hamma imkoniyatlar ishlaydi, birozdan keyin qayta yozib ko'ring!")
SOON = {
    "image": "Rasm yaratish tez kunda ishga tushadi.",
    "video": "Video yaratish tez kunda ishga tushadi.",
    "chat": "AI suhbat tez kunda ishga tushadi.",
}


def features() -> dict[str, bool]:
    from .llm import free

    s = get_settings()
    ai = bool(s.anthropic_api_key) or free.enabled()
    return {
        "chat": ai,
        "ai_sites": ai,       # site/presentation building from a brief
        "ai_bots": ai,        # bots that answer with AI
        "agent_reminders": ai,
        "image": bool(s.openai_api_key),
        "video": bool(s.replicate_api_token),
        "templates": True,
        "reminders": True,
    }
