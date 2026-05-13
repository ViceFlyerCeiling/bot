"""
Booking repository: CRUD для услуг, слотов и бронирований.
Генерация слотов из конфига при старте.
"""

from datetime import datetime, timedelta
from typing import Optional

from core.db import get_db, retry_on_locked
from core.logging_setup import get_logger

logger = get_logger(__name__)


# ── Услуги ──

@retry_on_locked()
async def get_services() -> list[tuple]:
    """Возвращает [(id, name, duration_minutes), ...]."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, name, duration_minutes FROM services ORDER BY id"
    )
    return await cursor.fetchall()


@retry_on_locked()
async def get_service(service_id: int) -> Optional[tuple]:
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, name, duration_minutes FROM services WHERE id=?",
        (service_id,),
    )
    return await cursor.fetchone()


@retry_on_locked()
async def add_service(name: str, duration_minutes: int = 60) -> int:
    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO services (name, duration_minutes) VALUES (?, ?)",
        (name, duration_minutes),
    )
    await db.commit()
    return cursor.lastrowid


# ── Слоты ──

@retry_on_locked()
async def get_available_dates(service_id: int) -> list[str]:
    """Возвращает список дат, на которые есть свободные слоты."""
    db = await get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    cursor = await db.execute(
        """SELECT DISTINCT date FROM slots
           WHERE service_id=? AND is_booked=0 AND date >= ?
           ORDER BY date""",
        (service_id, today),
    )
    rows = await cursor.fetchall()
    return [r[0] for r in rows]


@retry_on_locked()
async def get_available_slots(service_id: int, date: str) -> list[tuple]:
    """Возвращает [(slot_id, time), ...] свободных слотов."""
    db = await get_db()
    cursor = await db.execute(
        """SELECT id, time FROM slots
           WHERE service_id=? AND date=? AND is_booked=0
           ORDER BY time""",
        (service_id, date),
    )
    return await cursor.fetchall()


@retry_on_locked()
async def get_slot(slot_id: int) -> Optional[dict]:
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, service_id, date, time, is_booked FROM slots WHERE id=?",
        (slot_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "service_id": row[1],
        "date": row[2],
        "time": row[3],
        "is_booked": row[4],
    }


# ── Бронирование ──

@retry_on_locked()
async def book_slot(
    slot_id: int, user_id: int, name: str, phone: str
) -> int:
    """Бронирует слот, возвращает booking_id."""
    db = await get_db()

    # Проверяем что слот ещё свободен
    cursor = await db.execute(
        "SELECT is_booked FROM slots WHERE id=?", (slot_id,)
    )
    row = await cursor.fetchone()
    if not row or row[0] == 1:
        raise ValueError("Slot already booked")

    # Отмечаем слот как занятый
    await db.execute("UPDATE slots SET is_booked=1 WHERE id=?", (slot_id,))

    # Создаём бронирование
    cursor = await db.execute(
        "INSERT INTO bookings (user_id, slot_id, name, phone, status) VALUES (?, ?, ?, ?, 'active')",
        (user_id, slot_id, name, phone),
    )
    await db.commit()
    booking_id = cursor.lastrowid
    logger.info(f"Booking created: id={booking_id}, slot={slot_id}, user={user_id}")
    return booking_id


@retry_on_locked()
async def cancel_booking(booking_id: int) -> bool:
    """Освобождает слот и отменяет бронирование."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT slot_id FROM bookings WHERE id=? AND status='active'",
        (booking_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return False

    slot_id = row[0]
    await db.execute(
        "UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,)
    )
    await db.execute("UPDATE slots SET is_booked=0 WHERE id=?", (slot_id,))
    await db.commit()
    logger.info(f"Booking cancelled: id={booking_id}, slot={slot_id}")
    return True


@retry_on_locked()
async def get_user_bookings(user_id: int) -> list[dict]:
    """Активные бронирования пользователя."""
    db = await get_db()
    cursor = await db.execute(
        """SELECT b.id, s.date, s.time, sv.name
           FROM bookings b
           JOIN slots s ON b.slot_id = s.id
           JOIN services sv ON s.service_id = sv.id
           WHERE b.user_id=? AND b.status='active'
           ORDER BY s.date, s.time""",
        (user_id,),
    )
    rows = await cursor.fetchall()
    return [
        {"id": r[0], "date": r[1], "time": r[2], "service": r[3]}
        for r in rows
    ]


# ── Генерация слотов ──

@retry_on_locked()
async def generate_slots(config: dict) -> int:
    """
    Генерирует слоты из config.yaml при старте.
    Не перезаписывает существующие.

    config format:
    {
        "days_ahead": 7,
        "work_hours": {"start": "10:00", "end": "19:00"},
        "slot_interval": 60,
        "days_off": [6, 7]  # суббота, воскресенье (isoweekday)
    }

    Возвращает количество созданных слотов.
    """
    db = await get_db()
    services = await get_services()
    if not services:
        logger.warning("No services found, skipping slot generation")
        return 0

    days_ahead = config.get("days_ahead", 7)
    work_hours = config.get("work_hours", {"start": "10:00", "end": "19:00"})
    interval = config.get("slot_interval", 60)
    days_off = set(config.get("days_off", []))

    start_hour, start_min = map(int, work_hours["start"].split(":"))
    end_hour, end_min = map(int, work_hours["end"].split(":"))

    today = datetime.now().date()
    created = 0

    for day_offset in range(days_ahead):
        date = today + timedelta(days=day_offset)

        # Пропускаем выходные
        if date.isoweekday() in days_off:
            continue

        date_str = date.strftime("%Y-%m-%d")

        for svc_id, _, duration in services:
            # Генерируем слоты по интервалу
            current = datetime.combine(date, datetime.min.time().replace(
                hour=start_hour, minute=start_min
            ))
            end_time = datetime.combine(date, datetime.min.time().replace(
                hour=end_hour, minute=end_min
            ))

            while current + timedelta(minutes=duration) <= end_time:
                time_str = current.strftime("%H:%M")

                # Проверяем, существует ли слот
                cursor = await db.execute(
                    "SELECT 1 FROM slots WHERE service_id=? AND date=? AND time=?",
                    (svc_id, date_str, time_str),
                )
                if not await cursor.fetchone():
                    await db.execute(
                        "INSERT INTO slots (service_id, date, time) VALUES (?, ?, ?)",
                        (svc_id, date_str, time_str),
                    )
                    created += 1

                current += timedelta(minutes=interval)

    await db.commit()
    logger.info(f"Generated {created} new slots for {days_ahead} days ahead")
    return created
