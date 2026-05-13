"""
Database: SQLite WAL, singleton connection, retry on locked.
Handlers НИКОГДА не вызывают get_db() напрямую — только через repository.
"""

import asyncio
import functools
import os
from typing import Optional

import aiosqlite

from core.logging_setup import get_logger

logger = get_logger(__name__)

_db: Optional[aiosqlite.Connection] = None


async def init_db(db_path: str, schema_parts: list[str]) -> None:
    """
    Открывает соединение, включает WAL, выполняет все schema_parts.
    schema_parts собираются из модулей: каждый модуль отдаёт свой SQL.
    """
    global _db

    # Создаём директорию для БД
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    _db = await aiosqlite.connect(db_path)
    await _db.execute("PRAGMA journal_mode=WAL;")

    # Таблица спам-контроля — часть ядра
    await _db.execute("""
        CREATE TABLE IF NOT EXISTS spam_control (
            user_id INTEGER PRIMARY KEY,
            last_request REAL NOT NULL
        );
    """)

    # Схемы модулей
    for sql in schema_parts:
        await _db.executescript(sql)

    await _db.commit()
    logger.info(f"Database initialized: {db_path} ({len(schema_parts)} module schemas)")


async def get_db() -> aiosqlite.Connection:
    """Возвращает глобальное соединение."""
    if _db is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _db


async def close_db() -> None:
    """Закрывает соединение при shutdown."""
    global _db
    if _db:
        await _db.close()
        _db = None
        logger.info("Database connection closed")


def retry_on_locked(max_retries: int = 3, delay: float = 0.5):
    """Декоратор: повтор при 'database is locked'."""

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except aiosqlite.OperationalError as e:
                    if "database is locked" in str(e).lower():
                        last_exc = e
                        logger.warning(
                            f"DB locked, retry {attempt + 1}/{max_retries}"
                        )
                        await asyncio.sleep(delay * (attempt + 1))
                    else:
                        raise
            raise last_exc

        return wrapper

    return decorator
