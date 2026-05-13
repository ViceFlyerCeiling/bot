"""
Google Sheets клиент через gspread.
Асинхронная обёртка через run_in_executor (gspread — sync library).
Retry при 429 (rate limit) с exponential backoff.
"""

import asyncio
import time
from typing import Optional

from core.logging_setup import get_logger

logger = get_logger(__name__)


class SheetsClient:
    """
    Обёртка над gspread для записи в Google Sheets.
    
    Инициализация:
        client = SheetsClient("credentials.json", "spreadsheet_id")
        await client.init()
    
    Использование:
        await client.append("Заявки", ["2024-01-01", "Иван", "+79991234567"])
    """

    def __init__(self, credentials_file: str, spreadsheet_id: str):
        self.credentials_file = credentials_file
        self.spreadsheet_id = spreadsheet_id
        self._gc = None
        self._spreadsheet = None
        self._cache: dict[str, object] = {}  # worksheet name → worksheet

    async def init(self) -> None:
        """Инициализирует gspread клиент."""
        try:
            import gspread

            loop = asyncio.get_running_loop()
            self._gc = await loop.run_in_executor(
                None,
                lambda: gspread.service_account(filename=self.credentials_file),
            )
            self._spreadsheet = await loop.run_in_executor(
                None,
                lambda: self._gc.open_by_key(self.spreadsheet_id),
            )
            logger.info(
                f"Connected to Google Sheet: {self._spreadsheet.title}"
            )
        except ImportError:
            logger.error(
                "gspread not installed. Run: pip install gspread"
            )
            raise
        except Exception as e:
            logger.error(f"Failed to connect to Google Sheets: {e}")
            raise

    def _get_worksheet(self, name: str):
        """Получает или кеширует worksheet по имени."""
        if name not in self._cache:
            self._cache[name] = self._spreadsheet.worksheet(name)
        return self._cache[name]

    async def append(
        self, worksheet_name: str, row: list, max_retries: int = 3
    ) -> None:
        """Добавляет строку в worksheet. Retry при 429."""
        loop = asyncio.get_running_loop()

        for attempt in range(max_retries):
            try:
                ws = self._get_worksheet(worksheet_name)
                await loop.run_in_executor(
                    None, lambda: ws.append_row(row, value_input_option="RAW")
                )
                return
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    delay = 2 ** attempt + 1
                    logger.warning(
                        f"Sheets rate limited, retry in {delay}s "
                        f"(attempt {attempt + 1}/{max_retries})"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"Sheets append error: {e}")
                    raise

        logger.error(
            f"All retries exhausted for worksheet '{worksheet_name}'"
        )

    async def batch_append(
        self, worksheet_name: str, rows: list[list], max_retries: int = 3
    ) -> None:
        """Добавляет несколько строк одним запросом (эффективнее для пакетов)."""
        loop = asyncio.get_running_loop()

        for attempt in range(max_retries):
            try:
                ws = self._get_worksheet(worksheet_name)
                await loop.run_in_executor(
                    None,
                    lambda: ws.append_rows(
                        rows, value_input_option="RAW"
                    ),
                )
                logger.info(
                    f"Batch appended {len(rows)} rows to '{worksheet_name}'"
                )
                return
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    delay = 2 ** attempt + 1
                    logger.warning(
                        f"Sheets rate limited, retry in {delay}s "
                        f"(attempt {attempt + 1}/{max_retries})"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"Sheets batch_append error: {e}")
                    raise

        logger.error(
            f"All retries exhausted for batch append to '{worksheet_name}'"
        )
