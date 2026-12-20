"""Public endpoints: generated sites and user-bot webhooks."""
import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from .. import billing
from ..db import SessionLocal
from ..models import Project, User
from ..services import userbots

log = logging.getLogger(__name__)
router = APIRouter(tags=["public"])

# The page runs in an opaque origin: its scripts work, but it can't read
# Riko's cookies/storage or call the API as the visitor.
SANDBOX_CSP = "sandbox allow-scripts allow-forms allow-popups allow-modals allow-downloads"

PAUSED = """<!DOCTYPE html><html lang="uz"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Riko</title>
<body style="font-family:system-ui;display:grid;place-items:center;min-height:90vh;color:#444">
<div style="text-align:center"><h2>Sahifa vaqtincha o'chirilgan</h2>
<p>Egasi obunani yangilagach yana ochiladi.</p></div></body></html>"""

BADGE = ('<a href="https://t.me/{bot}" target="_blank" rel="noopener" style="position:fixed;right:10px;'
         'bottom:10px;z-index:2147483647;font:12px system-ui;background:#111;color:#fff;padding:6px 10px;'
         'border-radius:14px;text-decoration:none;opacity:.8">Riko bilan yasalgan</a>')


@router.get("/s/{slug}", response_class=HTMLResponse)
def site(slug: str):
    from ..config import get_settings

    db = SessionLocal()
    try:
        p = db.query(Project).filter(Project.slug == slug).one_or_none()
        if p is None or p.kind not in ("site", "presentation"):
            raise HTTPException(404)
        owner = db.get(User, p.user_id)
        active = owner is not None and billing.plan_active(owner)
        html = p.html if active else PAUSED
    finally:
        db.close()
    if active:
        badge = BADGE.format(bot=get_settings().bot_username or "")
        idx = html.lower().rfind("</body>")
        html = html[:idx] + badge + html[idx:] if idx != -1 else html + badge
    return HTMLResponse(html, headers={
        "Content-Security-Policy": SANDBOX_CSP,
        "X-Robots-Tag": "noindex",
        "Referrer-Policy": "no-referrer",
    })


@router.get("/t/{key}", response_class=HTMLResponse)
def template_preview(key: str):
    """Catalog preview of a site template filled with its sample data."""
    from ..services import site_templates

    t = site_templates.get(key)
    if t is None:
        raise HTTPException(404)
    sample = {**t["sample"], "theme": next(iter(t["palettes"]))}
    return HTMLResponse(site_templates.render(key, sample), headers={
        "Content-Security-Policy": SANDBOX_CSP, "X-Robots-Tag": "noindex", "Cache-Control": "public, max-age=600"})


@router.post("/ub/{project_id}")
async def user_bot_webhook(project_id: int, request: Request, background: BackgroundTasks,
                           x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    db = SessionLocal()
    try:
        p = db.get(Project, project_id)
        secret = p.bot_secret if p and p.kind == "bot" else ""
    finally:
        db.close()
    if not secret or not hmac.compare_digest(secret, x_telegram_bot_api_secret_token or ""):
        raise HTTPException(403)
    update = await request.json()
    background.add_task(_handle, project_id, update)
    return {"ok": True}


async def _handle(project_id: int, update: dict) -> None:
    db = SessionLocal()
    try:
        p = db.get(Project, project_id)
        if p:
            await userbots.handle_update(db, p, update)
    except Exception:  # noqa: BLE001
        log.exception("user bot %s update failed", project_id)
    finally:
        db.close()
