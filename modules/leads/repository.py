"""
Repository: CRUD-запросы к SQLite для заявок.
Не знает про бизнес-логику — только данные.
"""

from typing import Optional

from core.db import get_db, retry_on_locked
from core.logging_setup import get_logger
from modules.leads.schema import LeadData

logger = get_logger(__name__)


@retry_on_locked()
async def save_lead(lead: LeadData) -> int:
    """Сохраняет заявку, возвращает id."""
    db = await get_db()
    cursor = await db.execute(
        """INSERT INTO leads (user_id, username, name, phone, service, comment, source, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?)""",
        (
            lead.user_id,
            lead.username,
            lead.name,
            lead.phone,
            lead.service,
            lead.comment,
            lead.source,
            lead.created_at,
        ),
    )
    await db.commit()
    lead_id = cursor.lastrowid
    logger.info(f"Lead saved: id={lead_id}, user={lead.user_id}")
    return lead_id


@retry_on_locked()
async def get_lead(lead_id: int) -> Optional[dict]:
    """Возвращает заявку по id."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, user_id, username, name, phone, service, comment, source, status, created_at FROM leads WHERE id=?",
        (lead_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "user_id": row[1],
        "username": row[2],
        "name": row[3],
        "phone": row[4],
        "service": row[5],
        "comment": row[6],
        "source": row[7],
        "status": row[8],
        "created_at": row[9],
    }


@retry_on_locked()
async def check_spam(user_id: int, cooldown: int) -> bool:
    """True если можно принять заявку."""
    import time

    db = await get_db()
    cursor = await db.execute(
        "SELECT created_at FROM leads WHERE user_id=? ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    )
    row = await cursor.fetchone()
    if row is None:
        return True
    return (int(time.time()) - row[0]) >= cooldown


@retry_on_locked()
async def update_lead_status(lead_id: int, status: str) -> None:
    """Обновляет статус заявки."""
    db = await get_db()
    await db.execute(
        "UPDATE leads SET status=? WHERE id=?",
        (status, lead_id),
    )
    await db.commit()


@retry_on_locked()
async def get_pending_leads(limit: int = 10) -> list[dict]:
    """Возвращает необработанные заявки."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, user_id, username, name, phone, service, comment FROM leads WHERE status='new' ORDER BY created_at LIMIT ?",
        (limit,),
    )
    rows = await cursor.fetchall()
    return [
        {
            "id": r[0], "user_id": r[1], "username": r[2],
            "name": r[3], "phone": r[4], "service": r[5], "comment": r[6],
        }
        for r in rows
    ]
