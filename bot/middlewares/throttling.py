"""
Anti-flood throttling middleware.
Ограничивает частоту сообщений от одного пользователя.
"""

import time
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, types


class ThrottlingMiddleware(BaseMiddleware):
    """Пропускает не более 1 сообщения в `rate_limit` секунд от пользователя."""

    def __init__(self, rate_limit: float = 0.5):
        self.rate_limit = rate_limit
        self._cache: Dict[int, float] = {}
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: types.TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)

        user_id = user.id
        now = time.monotonic()
        last = self._cache.get(user_id, 0)

        if now - last < self.rate_limit:
            # Throttled — тихо пропускаем
            return None

        self._cache[user_id] = now
        return await handler(event, data)
