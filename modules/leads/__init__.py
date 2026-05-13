"""
Модуль сбора заявок (leads).
Экспортирует router и SCHEMA_SQL для автоматической регистрации.
"""

from modules.leads.handlers import router

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    username TEXT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    service TEXT,
    comment TEXT,
    source TEXT DEFAULT 'bot',
    status TEXT DEFAULT 'new',
    created_at INTEGER DEFAULT (strftime('%s','now'))
);
CREATE INDEX IF NOT EXISTS idx_leads_user_id ON leads(user_id);
CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at);
"""

__all__ = ["router", "SCHEMA_SQL"]
