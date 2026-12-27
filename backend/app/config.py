"""Riko settings, loaded from the repo-root .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
MEDIA_DIR = BACKEND_DIR / "media"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(REPO_ROOT / ".env"), str(BACKEND_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Telegram ---
    bot_token: str = ""
    bot_username: str = ""            # without @, used for links
    # Secret path segment + X-Telegram-Bot-Api-Secret-Token for the main bot webhook
    webhook_secret: str = "change-me"
    # How old a mini app initData may be before we refuse it (seconds)
    init_data_max_age: int = 86400
    # Comma-separated Telegram ids with admin rights (stats, refunds)
    admin_ids: str = ""

    # --- Public URLs ---
    # https origin where the backend (and the built frontend) is served, e.g. https://riko.uz
    public_base_url: str = "http://localhost:8000"

    # --- Claude ---
    anthropic_api_key: str = ""
    # Model tiers shown in the picker. Change ids here, not in code.
    model_lite: str = "claude-haiku-5-5"
    model_pro: str = "claude-sonnet-5-5"
    model_max: str = "claude-opus-5-5"
    # Model that writes sites and presentations (long HTML output)
    site_model: str = "claude-opus-5-5"
    chat_max_tokens: int = 16000
    # Dialog length cap (messages); after it the user is asked to start a new dialog
    dialog_max_messages: int = 200

    # --- OpenAI (optional: GPT chat tier and image generation) ---
    openai_api_key: str = ""
    openai_chat_model: str = ""       # empty = GPT tier hidden
    openai_chat_label: str = "GPT"
    image_model: str = "gpt-image-1"
    image_quality: str = "medium"     # low | medium | high

    # --- Free AI (optional): any OpenAI-compatible free tier ---
    # provider: gemini | groq | openrouter | custom (then set free_ai_base_url)
    free_ai_provider: str = "gemini"
    free_ai_api_key: str = ""
    free_ai_model: str = ""           # empty = provider default (see llm/free.py)
    free_ai_base_url: str = ""
    free_ai_fallback_models: str = ""  # comma list tried on rate limits; empty = provider default
    free_ai_reasoning: str = "low"     # less thinking = faster replies; "" = provider default
    chat_history_window: int = 30      # messages of history sent with each turn
    # answer mentions in groups with the free AI (falls back to fixed replies)
    group_ai_replies: bool = True

    # --- Video (Replicate) ---
    replicate_api_token: str = ""
    video_model: str = "minimax/video-01"   # owner/name on replicate.com

    # --- Security ---
    # Fernet key for encrypting user bot tokens. Generate:
    #   python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"
    encryption_key: str = ""
    # Local development only: accept X-Dev-User header instead of Telegram initData
    dev_mode: bool = False

    # --- Billing ---
    trial_days: int = 7
    trial_credits: int = 40
    quest_reward: int = 100

    # --- Misc ---
    default_timezone: str = "Asia/Tashkent"
    database_url: str = "sqlite:///./riko.db"
    cors_origins: str = "*"

    def admin_id_set(self) -> set[int]:
        return {int(x) for x in self.admin_ids.split(",") if x.strip().isdigit()}

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()
