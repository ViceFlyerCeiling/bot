"""
Сервис уведомлений: отправка сообщений админам и пользователям.
Ошибки логируются, но не бросаются — чтобы не ломать основной поток.
"""

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError

from core.logging_setup import get_logger

logger = get_logger(__name__)


async def notify_admin(bot: Bot, admin_ids: list[int], text: str) -> None:
    """Шлёт сообщение всем админам. Ошибки логирует, не бросает."""
    for admin_id in admin_ids:
        try:
            await bot.send_message(admin_id, text)
        except TelegramForbiddenError:
            logger.warning(f"Admin {admin_id} blocked the bot")
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")


async def notify_user(bot: Bot, user_id: int, text: str) -> None:
    """Шлёт пользователю. TelegramForbiddenError → логирует."""
    try:
        await bot.send_message(user_id, text)
    except TelegramForbiddenError:
        logger.warning(f"User {user_id} blocked the bot")
    except Exception as e:
        logger.error(f"Failed to notify user {user_id}: {e}")
