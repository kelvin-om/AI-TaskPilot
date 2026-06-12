from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ─── LLM ─────────────────────────────────────────────────
    gemini_api_key: str = ""

    # ─── Google Chat (Primary Communication Platform) ─────────
    # HTTP Bot mode: Google Chat sends POST to your webhook URL
    # No token needed for public bots; set verification_token for security
    google_chat_verification_token: str = ""
    # For async mode (proactive messages): path to service account JSON file
    google_service_account_json: str = ""
    # Google Chat Space ID for proactive scheduler messages
    google_chat_space_id: str = ""

    # ─── Telegram (Optional Secondary) ───────────────────────
    telegram_bot_token: str = ""
    telegram_webhook_url: str = ""

    # ─── Database ────────────────────────────────────────────
    database_url: str = "sqlite:///./tasks.db"

    # ─── App ─────────────────────────────────────────────────
    app_name: str = "AI-TaskPilot"
    debug: bool = True

    # ─── Scheduler ───────────────────────────────────────────
    daily_briefing_hour: int = 9
    daily_briefing_minute: int = 0
    overdue_check_interval_hours: int = 2

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
