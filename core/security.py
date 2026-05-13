"""
Безопасность: AdminFilter, SpamMiddleware, HMAC для callback_data.
"""

import hashlib
import hmac
import time

from aiogram import types
from aiogram.filters import BaseFilter

from core.logging_setup import get_logger

logger = get_logger(__name__)


class AdminFilter(BaseFilter):
    """Пропускает только сообщения от админов."""

    def __init__(self, admin_ids: list[int]):
        self.admin_ids = admin_ids

    async def __call__(self, message: types.Message) -> bool:
        return message.from_user.id in self.admin_ids


class SpamMiddleware:
    """
    Проверяет через БД, может ли пользователь отправить заявку.
    Используется в leads/service.py, не как aiogram middleware,
    а как вызываемый сервис (для гибкости).
    """

    def __init__(self, cooldown: int = 300):
        self.cooldown = cooldown

    async def is_allowed(self, user_id: int) -> bool:
        """True если можно принять заявку (прошло достаточно времени)."""
        from core.db import get_db

        db = await get_db()
        cursor = await db.execute(
            "SELECT last_request FROM spam_control WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        now = time.time()

        if row is None:
            await db.execute(
                "INSERT INTO spam_control (user_id, last_request) VALUES (?, ?)",
                (user_id, now),
            )
            await db.commit()
            return True

        if now - row[0] < self.cooldown:
            return False

        await db.execute(
            "UPDATE spam_control SET last_request = ? WHERE user_id = ?",
            (now, user_id),
        )
        await db.commit()
        return True


# ── HMAC для callback_data ──

def sign_callback(data: str, secret: str) -> str:
    """Генерирует HMAC-подпись для callback_data."""
    key = secret.encode()
    msg = data.encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:16]


def verify_callback(data: str, sig: str, secret: str) -> bool:
    """Проверяет подпись callback_data."""
    expected = sign_callback(data, secret)
    return hmac.compare_digest(expected, sig)


def mask_phone(phone: str) -> str:
    """'+79991234567' → '+7999***4567' для логов."""
    if len(phone) > 6:
        return phone[:4] + "***" + phone[-4:]
    return "***"
