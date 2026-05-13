"""
Broadcast repository: управление таблицей пользователей.
"""

from typing import Optional

from core.db import get_db, retry_on_locked
from core.logging_setup import get_logger

logger = get_logger(__name__)


@retry_on_locked()
async def save_user(
    user_id: int,
    username: Optional[str] = None,
    first_name: Optional[str] = None,
) -> None:
    """Вызывается из user_tracker middleware при каждом сообщении."""
    db = await get_db()
    await db.execute(
        """INSERT INTO users (user_id, username, first_name)
           VALUES (?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET
               username = excluded.username,
               first_name = excluded.first_name""",
        (user_id, username, first_name),
    )
    await db.commit()


@retry_on_locked()
async def get_all_user_ids() -> list[int]:
    """Возвращает все user_id для рассылки."""
    db = await get_db()
    cursor = await db.execute("SELECT user_id FROM users")
    rows = await cursor.fetchall()
    return [r[0] for r in rows]


@retry_on_locked()
async def get_users_count() -> int:
    db = await get_db()
    cursor = await db.execute("SELECT COUNT(*) FROM users")
    row = await cursor.fetchone()
    return row[0] if row else 0
