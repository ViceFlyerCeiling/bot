"""
Handlers рассылки. Только для админов.
Команда: /broadcast <текст>
"""

from aiogram import F, Router, types
from aiogram.filters import Command

from core.logging_setup import get_logger
from core.registry import registry
from core.security import AdminFilter
from modules.broadcast import repository
from modules.broadcast.service import send_broadcast

logger = get_logger(__name__)

router = Router(name="broadcast")


@router.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message):
    """Рассылка: /broadcast <текст>"""
    # Проверка админа
    settings = registry.get("settings")
    if message.from_user.id not in settings.admin_chat_ids:
        return

    try:
        _, text = message.text.split(maxsplit=1)
    except ValueError:
        await message.answer("Использование: /broadcast <текст сообщения>")
        return

    user_count = await repository.get_users_count()
    await message.answer(
        f"📨 Начинаю рассылку для {user_count} пользователей..."
    )

    bot = registry.get("bot")
    result = await send_broadcast(bot, text)

    await message.answer(
        f"✅ Рассылка завершена!\n"
        f"Отправлено: {result['sent']}\n"
        f"Ошибок: {result['failed']}"
    )


@router.message(Command("users"))
async def cmd_users_count(message: types.Message):
    """Количество пользователей."""
    settings = registry.get("settings")
    if message.from_user.id not in settings.admin_chat_ids:
        return

    count = await repository.get_users_count()
    await message.answer(f"👥 Всего пользователей: {count}")
