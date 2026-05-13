"""
Маппинг полей модели → колонки таблицы.
Меняется под каждого клиента в config.yaml.
"""

from datetime import datetime

from modules.leads.schema import LeadData


# ── Leads ──

LEADS_COLUMNS = ["Дата", "Имя", "Телефон", "Услуга", "Комментарий", "Статус"]


def lead_to_row(lead: LeadData) -> list:
    """Конвертирует LeadData в строку для Google Sheets."""
    return [
        datetime.fromtimestamp(lead.created_at).strftime("%d.%m.%Y %H:%M"),
        lead.name,
        lead.phone,
        lead.service or "",
        lead.comment or "",
        "Новая",
    ]


# ── Bookings ──

BOOKINGS_COLUMNS = ["Дата", "Время", "Услуга", "Имя", "Телефон", "Статус"]


def booking_to_row(booking: dict) -> list:
    """Конвертирует данные бронирования в строку для Google Sheets."""
    return [
        booking.get("date", ""),
        booking.get("time", ""),
        booking.get("service", ""),
        booking.get("name", ""),
        booking.get("phone", ""),
        booking.get("status", "active"),
    ]
