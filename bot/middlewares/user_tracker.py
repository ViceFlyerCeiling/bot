"""
User tracker middleware.
При каждом Message от пользователя сохраняет user_id, username, first_name.
Нужно для рассылок (broadcast). Работает тихо, не блокирует апдейт.
"""

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, types

from core.logging_setup import get_logger

logger = get_logger(__name__)


class UserTrackerMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: types.TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is not None:
            try:
                from core.db import get_db

                db = await get_db()
                await db.execute(
                    """INSERT INTO users (user_id, username, first_name)
                       VALUES (?, ?, ?)
                       ON CONFLICT(user_id) DO UPDATE SET
                           username = excluded.username,
                           first_name = excluded.first_name""",
                    (user.id, user.username, user.first_name),
                )
                await db.commit()
            except Exception as e:
                # Тихо логируем, не блокируем обработку
                logger.debug(f"User tracker error: {e}")

        return await handler(event, data)
