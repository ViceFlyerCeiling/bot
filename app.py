"""
Bot Platform — точка входа.
Один фреймворк, модули подключаются флагом в .env.
"""

import asyncio
import signal
import sys

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

load_dotenv()

from core.settings import load_settings
from core.logging_setup import setup_logging
from core.lifecycle import on_startup, on_shutdown
from bot.dispatcher import build_dispatcher


async def main():
    settings = load_settings()
    logger = setup_logging(settings)

    # Bot
    bot_session = (
        AiohttpSession(proxy=settings.proxy_url)
        if settings.proxy_url
        else AiohttpSession()
    )
    bot = Bot(token=settings.bot_token, session=bot_session)

    # Dispatcher
    dp = build_dispatcher(settings)

    # AdminFilter для catalog
    if settings.enable_catalog:
        try:
            from modules.catalog.handlers import setup_admin_filter
            setup_admin_filter(settings.admin_chat_ids)
        except ImportError:
            pass

    # Lifecycle
    async def _startup():
        await on_startup(bot, settings)

    async def _shutdown():
        await on_shutdown(bot, settings)

    dp.startup.register(_startup)
    dp.shutdown.register(_shutdown)

    logger.info("Starting bot...")

    try:
        await dp.start_polling(bot)
    finally:
        await _shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
