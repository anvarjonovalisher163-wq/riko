"""Point the main bot at this server: webhook, menu button, commands.

Run once after deploy (and after changing PUBLIC_BASE_URL or WEBHOOK_SECRET):
    cd backend && python -m scripts.setup_bot
"""
import asyncio

from app.config import get_settings
from app.services import tg


async def main() -> None:
    s = get_settings()
    base = s.public_base_url.rstrip("/")
    if not base.startswith("https://"):
        raise SystemExit("PUBLIC_BASE_URL must be https:// (Telegram requires it)")
    await tg.call("setWebhook", url=f"{base}/tg/{s.webhook_secret}", secret_token=s.webhook_secret,
                  allowed_updates=["message", "pre_checkout_query", "message_reaction"], drop_pending_updates=False)
    await tg.call("setChatMenuButton", menu_button={"type": "web_app", "text": "Riko",
                                                     "web_app": {"url": base}})
    await tg.call("setMyCommands", commands=[
        {"command": "start", "description": "Boshlash"},
        {"command": "app", "description": "Ilovani ochish"},
        {"command": "new", "description": "Yangi suhbat"},
    ])
    me = await tg.call("getMe")
    print(f"OK: @{me['username']} -> {base}")


if __name__ == "__main__":
    asyncio.run(main())
