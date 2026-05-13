"""
Сервис рассылки: отправляет сообщение всем пользователям
с throttling и обработкой блокировок.
"""

import asyncio
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError

from core.logging_setup import get_logger
from modules.broadcast import repository

logger = get_logger(__name__)


async def send_broadcast(
    bot: Bot,
    text: str,
    photo_id: Optional[str] = None,
) -> dict:
    """
    Рассылает всем пользователям.
    Задержка 50ms между сообщениями (лимит Telegram: 30 msg/sec).
    TelegramForbiddenError — тихо пропускаем (бот заблокирован).
    Возвращает {"sent": N, "failed": M}.
    """
    user_ids = await repository.get_all_user_ids()
    sent = 0
    failed = 0

    for user_id in user_ids:
        try:
            if photo_id:
                await bot.send_photo(user_id, photo=photo_id, caption=text)
            else:
                await bot.send_message(user_id, text)
            sent += 1
        except TelegramForbiddenError:
            # Пользователь заблокировал бота
            failed += 1
        except Exception as e:
            logger.error(f"Broadcast failed for {user_id}: {e}")
            failed += 1

        # Throttle: 50ms → ~20 msg/sec (безопасный лимит)
        await asyncio.sleep(0.05)

    logger.info(f"Broadcast complete: sent={sent}, failed={failed}")
    return {"sent": sent, "failed": failed}
