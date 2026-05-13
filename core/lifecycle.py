"""
Жизненный цикл приложения: startup, shutdown, сборка схем из модулей.
"""

import importlib
from typing import Optional

import aiohttp
from aiogram import Bot

from core.db import init_db, close_db
from core.logging_setup import get_logger, setup_logging
from core.registry import registry
from core.settings import BotSettings
from core.security import SpamMiddleware
from integrations.webhook_client import WebhookClient

logger = get_logger(__name__)

# Маппинг флагов → модулей
MODULE_MAP = {
    "enable_leads": "modules.leads",
    "enable_catalog": "modules.catalog",
    "enable_broadcast": "modules.broadcast",
    "enable_booking": "modules.booking",
}


def collect_schemas(settings: BotSettings) -> list[str]:
    """
    Собирает SCHEMA_SQL из каждого активного модуля.
    Каждый модуль экспортирует SCHEMA_SQL: str в своём __init__.py.
    """
    schemas = []
    for flag, module_path in MODULE_MAP.items():
        if getattr(settings, flag, False):
            try:
                mod = importlib.import_module(module_path)
                if hasattr(mod, "SCHEMA_SQL"):
                    schemas.append(mod.SCHEMA_SQL)
                    logger.info(f"Schema loaded: {module_path}")
            except ImportError as e:
                logger.warning(f"Module {module_path} not found, skipping: {e}")
    return schemas


async def on_startup(bot: Bot, settings: BotSettings) -> None:
    """
    1. init_db(collect_schemas())
    2. создать aiohttp.ClientSession
    3. зарегистрировать сервисы в registry
    """
    # DB
    schemas = collect_schemas(settings)
    await init_db(settings.db_path, schemas)

    # HTTP session
    connector = aiohttp.TCPConnector(limit=50, limit_per_host=10)
    session = aiohttp.ClientSession(connector=connector)
    registry.register("session", session)

    # Webhook client
    webhook_client = WebhookClient(
        session=session,
        max_retries=settings.max_retries,
        base_backoff=settings.backoff_base,
    )
    registry.register("webhook", webhook_client)

    # Spam middleware
    spam = SpamMiddleware(cooldown=settings.spam_cooldown)
    registry.register("spam", spam)

    # Bot ref
    registry.register("bot", bot)
    registry.register("settings", settings)

    # Redis (optional)
    redis_conn: Optional[object] = None
    if settings.use_redis:
        try:
            import redis.asyncio as aioredis

            redis_conn = await aioredis.from_url(
                settings.redis_url, encoding="utf-8", decode_responses=True
            )
            await redis_conn.ping()
            registry.register("redis", redis_conn)
            logger.info("Connected to Redis")
        except Exception as e:
            logger.warning(f"Redis connection failed, continuing without: {e}")

    # Start module-specific services
    if settings.enable_leads:
        try:
            from modules.leads.service import LeadService

            lead_service = LeadService(
                bot=bot,
                webhook_client=webhook_client,
                settings=settings,
            )
            await lead_service.start()
            registry.register("lead_service", lead_service)
        except ImportError:
            logger.warning("leads module not available")

    # Booking: генерация слотов при старте
    if settings.enable_booking:
        try:
            from modules.booking.repository import generate_slots

            # Дефолтный конфиг (TODO: загрузка из config.yaml)
            booking_config = {
                "days_ahead": 7,
                "work_hours": {"start": "10:00", "end": "19:00"},
                "slot_interval": 60,
                "days_off": [6, 7],
            }
            count = await generate_slots(booking_config)
            logger.info(f"Booking slots generated: {count} new slots")
        except ImportError:
            logger.warning("booking module not available")
        except Exception as e:
            logger.error(f"Failed to generate booking slots: {e}")

    # Sheets: инициализация клиента
    if settings.enable_sheets:
        try:
            from modules.sheets.client import SheetsClient

            # TODO: загрузка credentials и spreadsheet_id из config.yaml
            sheets = SheetsClient(
                credentials_file="credentials.json",
                spreadsheet_id="",  # будет из config.yaml
            )
            # Не вызываем init() тут — он упадёт без реального spreadsheet_id
            registry.register("sheets", sheets)
            logger.info("Sheets client registered (init deferred)")
        except ImportError:
            logger.warning("sheets module not available (install gspread)")
        except Exception as e:
            logger.error(f"Failed to init sheets: {e}")

    logger.info("Bot started")


async def on_shutdown(bot: Bot, settings: BotSettings) -> None:
    """Graceful shutdown: закрываем всё в правильном порядке."""
    # Stop lead processor
    if registry.has("lead_service"):
        lead_service = registry.get("lead_service")
        await lead_service.stop()

    # Close bot session
    await bot.session.close()

    # Close HTTP session
    if registry.has("session"):
        session = registry.get("session")
        await session.close()

    # Close Redis
    if registry.has("redis"):
        redis_conn = registry.get("redis")
        await redis_conn.close()
        logger.info("Redis connection closed")

    # Close DB
    await close_db()
    logger.info("Bot stopped")
