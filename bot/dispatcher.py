"""
Собирает Dispatcher: storage, middlewares, роутеры по feature flags.
"""

import importlib

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.middlewares.throttling import ThrottlingMiddleware
from bot.middlewares.user_tracker import UserTrackerMiddleware
from core.logging_setup import get_logger
from core.settings import BotSettings

logger = get_logger(__name__)

# Маппинг флагов → модулей с роутерами
ROUTER_MAP = {
    "enable_leads": "modules.leads",
    "enable_catalog": "modules.catalog",
    "enable_broadcast": "modules.broadcast",
    "enable_booking": "modules.booking",
}


def build_dispatcher(settings: BotSettings) -> Dispatcher:
    """Создаёт Dispatcher с нужным storage и подключает модули по флагам."""

    # Storage
    if settings.use_redis:
        try:
            from aiogram.fsm.storage.redis import RedisStorage

            storage = RedisStorage.from_url(
                settings.redis_url,
                state_ttl=settings.fsm_ttl,
                data_ttl=settings.fsm_ttl,
            )
            logger.info("Using RedisStorage for FSM")
        except ImportError:
            logger.warning("redis not installed, falling back to MemoryStorage")
            storage = MemoryStorage()
    else:
        storage = MemoryStorage()
        logger.info("Using MemoryStorage for FSM")

    dp = Dispatcher(storage=storage)

    # Middlewares — всегда
    dp.message.middleware(ThrottlingMiddleware(rate_limit=0.5))
    dp.message.middleware(UserTrackerMiddleware())

    # Роутеры — по флагам
    for flag, module_path in ROUTER_MAP.items():
        if getattr(settings, flag, False):
            try:
                mod = importlib.import_module(module_path)
                if hasattr(mod, "router"):
                    dp.include_router(mod.router)
                    logger.info(f"Router loaded: {module_path}")
                # Подключаем admin_router если есть
                if hasattr(mod, "admin_router"):
                    dp.include_router(mod.admin_router)
                    logger.info(f"Admin router loaded: {module_path}")
            except ImportError as e:
                logger.warning(f"Module {module_path} not found, skipping: {e}")

    return dp
