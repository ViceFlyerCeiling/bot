"""
Бизнес-логика заявок: сохранение → вебхук → уведомление.
Фоновый worker забирает pending-заявки и отправляет в интеграции.
"""

import asyncio
from typing import Optional

from aiogram import Bot

from core.logging_setup import get_logger, mask_sensitive
from core.settings import BotSettings
from integrations.webhook_client import WebhookClient
from modules.leads import repository
from modules.leads.schema import LeadData

logger = get_logger(__name__)


class LeadService:
    """
    Основной сервис заявок.
    - process_lead(): сохраняет в БД + ставит в очередь обработки
    - Background worker: забирает pending, отправляет вебхуки, уведомляет админов
    """

    def __init__(self, bot: Bot, webhook_client: WebhookClient, settings: BotSettings):
        self.bot = bot
        self.webhook_client = webhook_client
        self.settings = settings
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()

    async def start(self):
        """Запускает фоновый worker."""
        self._task = asyncio.create_task(self._worker_loop())
        logger.info("LeadService worker started")

    async def stop(self):
        """Останавливает фоновый worker."""
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("LeadService worker stopped")

    async def process_lead(self, lead: LeadData) -> int:
        """
        1. Сохраняет заявку в БД
        2. Возвращает lead_id
        Worker подхватит и отправит вебхуки.
        """
        lead_id = await repository.save_lead(lead)
        logger.info(f"Lead queued: {mask_sensitive(lead.model_dump())}")
        return lead_id

    # ── Background worker ──

    async def _worker_loop(self):
        """Цикл обработки: забирает pending, отправляет, отмечает статус."""
        while not self._stop_event.is_set():
            try:
                pending = await repository.get_pending_leads(limit=10)
                if pending:
                    for lead_data in pending:
                        if self._stop_event.is_set():
                            break
                        success = await self._send_lead(lead_data)
                        status = "sent" if success else "failed"
                        await repository.update_lead_status(lead_data["id"], status)
                        if not success:
                            logger.error(f"Lead {lead_data['id']} permanently failed")
                await asyncio.sleep(5 if not pending else 1)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception(f"Worker loop error: {e}")
                await asyncio.sleep(5)

    async def _send_lead(self, lead: dict) -> bool:
        """Отправляет заявку в вебхуки и уведомляет админов."""
        payload = {
            "name": lead["name"],
            "phone": lead["phone"],
            "service": lead.get("service", ""),
            "comment": lead.get("comment", ""),
            "username": lead.get("username", ""),
        }
        try:
            results = await asyncio.gather(
                self.webhook_client.post_with_retry(
                    self.settings.sheets_webhook_url, payload
                ),
                self.webhook_client.post_with_retry(
                    self.settings.crm_webhook_url, payload
                ),
                self._notify_admins(lead),
                return_exceptions=True,
            )
            sheets_ok = results[0] if not isinstance(results[0], Exception) else False
            crm_ok = results[1] if not isinstance(results[1], Exception) else False
            if isinstance(results[2], Exception):
                logger.error(f"Admin notify failed: {results[2]}")
            return sheets_ok and crm_ok
        except Exception:
            logger.exception(f"Unexpected error sending lead {lead.get('id')}")
            return False

    async def _notify_admins(self, lead: dict) -> bool:
        """Уведомляет всех админов о новой заявке."""
        text = (
            f"📩 Новая заявка\n"
            f"👤 {lead['name']}\n"
            f"📞 {lead['phone']}\n"
            f"🔧 {lead.get('service', 'не указана')}\n"
            f"💬 {lead.get('comment') or 'нет'}\n"
            f"👤 @{lead['username']}" if lead.get("username") else ""
        )
        for admin_id in self.settings.admin_chat_ids:
            try:
                await self.bot.send_message(admin_id, text)
            except Exception as e:
                logger.error(f"Failed to notify admin {admin_id}: {e}")
                return False
        return True
