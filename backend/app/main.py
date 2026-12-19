import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import scheduler
from .config import MEDIA_DIR, REPO_ROOT, get_settings
from .db import init_db
from .routers import chat, me, payments, projects, public, reminders, studio, telegram

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx logs full request URLs at INFO, and Telegram URLs contain the bot token
for _noisy in ("httpx", "httpcore"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if os.environ.get("RIKO_NO_SCHEDULER") != "1":
        scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title="Riko", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list(), allow_methods=["*"],
                   allow_headers=["*"])

for r in (me.router, chat.router, studio.router, projects.router, reminders.router,
          payments.router, telegram.router, public.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"ok": True}


MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

# Built mini app (frontend/dist) is served from the same origin in production.
_dist = REPO_ROOT / "frontend" / "dist"
if _dist.exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="app")
