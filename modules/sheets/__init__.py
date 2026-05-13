"""
Модуль Google Sheets интеграции.
Позволяет записывать заявки и бронирования в Google Таблицы.
"""

from modules.sheets.client import SheetsClient
from modules.sheets.mapping import lead_to_row, LEADS_COLUMNS

__all__ = ["SheetsClient", "lead_to_row", "LEADS_COLUMNS"]
