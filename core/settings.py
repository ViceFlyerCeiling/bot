"""
Центральная конфигурация платформы.
Все настройки читаются из .env, валидируются Pydantic при старте.
"""

import sys
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BotSettings(BaseSettings):
    # ── Обязательные ──
    bot_token: str = Field(..., min_length=1)
    admin_chat_ids: list[int] = Field(..., min_length=1)
    bot_secret: str = "change-me-in-production"

    # ── Интеграции ──
    sheets_webhook_url: str = ""
    crm_webhook_url: str = ""

    # ── Хранилища ──
    db_path: str = "data/bot.db"
    redis_url: str = "redis://localhost:6379/0"
    use_redis: bool = False

    # ── Логи ──
    log_level: str = "INFO"
    log_format: str = "json"  # json | plain
    log_file: str = "logs/bot.log"

    # ── Параметры ──
    max_retries: int = 3
    backoff_base: float = 1.0
    spam_cooldown: int = 300
    fsm_ttl: int = 1800
    items_per_page: int = 5
    proxy_url: Optional[str] = None

    # ── Feature flags ──
    enable_leads: bool = True
    enable_booking: bool = False
    enable_catalog: bool = False
    enable_broadcast: bool = False
    enable_sheets: bool = False
    enable_ai: bool = False
    enable_payments: bool = False

    @field_validator("admin_chat_ids", mode="before")
    @classmethod
    def parse_admin_ids(cls, v):
        if isinstance(v, str):
            return [int(x.strip()) for x in v.split(",") if x.strip()]
        return v

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


def load_settings() -> BotSettings:
    """Загружает настройки, при ошибке — корректно завершает процесс."""
    try:
        return BotSettings()
    except Exception as e:
        print(f"❌ Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
