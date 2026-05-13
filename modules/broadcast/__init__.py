"""
Модуль рассылок (broadcast).
"""

from modules.broadcast.handlers import router

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    registered_at INTEGER DEFAULT (strftime('%s','now'))
);
"""

__all__ = ["router", "SCHEMA_SQL"]
