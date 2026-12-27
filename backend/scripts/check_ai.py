"""Check the free AI used for group replies: python -m scripts.check_ai (prints no keys)."""
import asyncio

from app.config import get_settings
from app.llm import free


async def main() -> None:
    s = get_settings()
    print("GROUP_AI_REPLIES:", s.group_ai_replies)
    print("FREE_AI_PROVIDER:", s.free_ai_provider)
    print("FREE_AI_API_KEY:", "bor" if s.free_ai_api_key else "YO'Q (bo'sh)")
    cfg = free.config()
    if not cfg:
        print("Natija: tekin AI ulanmagan, guruhda tayyor javoblar ishlatiladi.")
        return
    print("Modellar (navbat bilan):", ", ".join(free.models()))
    try:
        text = await free.complete("Qisqa javob ber.", "Salom, qalaysan?", max_tokens=2500)
    except Exception as e:  # noqa: BLE001
        body = getattr(e, "body", None)
        print("Natija: XATO ->", type(e).__name__, str(e)[:300])
        if body:
            print("Tafsilot:", str(body)[:600])
        return
    print("Javob bergan model:", free.last_model)
    print("Natija:", "OK ->" if text else "BO'SH JAVOB", text[:200])


asyncio.run(main())
