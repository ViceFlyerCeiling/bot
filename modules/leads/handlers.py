"""
Handlers модуля заявок.
Принимает апдейт → вызывает service → отвечает пользователю.
НЕ лезет в БД напрямую.
"""

import re

from aiogram import F, Router, types
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext

from core.logging_setup import get_logger
from core.registry import registry
from core.security import sign_callback, verify_callback
from modules.leads import templates
from modules.leads.keyboards import (
    cancel_keyboard,
    confirm_keyboard,
    skip_keyboard,
    start_keyboard,
)
from modules.leads.schema import LeadData
from modules.leads.states import LeadForm

logger = get_logger(__name__)

router = Router(name="leads")

# ── Валидация ──

TEXT_MAX = 100
COMMENT_MAX = 500


def _validate_phone(raw: str) -> tuple[bool, str]:
    digits = re.sub(r"\D", "", raw)
    if not (10 <= len(digits) <= 15):
        return False, ""
    if len(digits) == 11 and digits.startswith(("7", "8")):
        return True, f"+7{digits[1:]}"
    if len(digits) == 12 and digits.startswith("375"):
        return True, f"+{digits}"
    return True, f"+{digits}"


# ── Команда /start ──

@router.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(templates.START_TEXT, reply_markup=start_keyboard())


# ── Начало формы ──

@router.message(F.text == "Оставить заявку", StateFilter(None))
async def start_form(message: types.Message, state: FSMContext):
    await state.update_data(username=message.from_user.username)
    await state.set_state(LeadForm.waiting_name)
    await message.answer(templates.ASK_NAME, reply_markup=cancel_keyboard())


# ── Отмена ──

@router.message(F.text == "🚫 Отмена")
async def cancel_anytime(message: types.Message, state: FSMContext):
    current = await state.get_state()
    if current is None:
        return
    await state.clear()
    await message.answer(templates.CANCEL_TEXT, reply_markup=start_keyboard())


# ── FSM шаги ──

@router.message(LeadForm.waiting_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    name = message.text.strip()[:TEXT_MAX]
    if not name:
        await message.answer("Имя не может быть пустым. Повторите:")
        return
    await state.update_data(name=name)
    await state.set_state(LeadForm.waiting_phone)
    await message.answer(templates.ASK_PHONE, reply_markup=cancel_keyboard())


@router.message(LeadForm.waiting_phone, F.text)
async def process_phone(message: types.Message, state: FSMContext):
    valid, clean = _validate_phone(message.text)
    if not valid:
        await message.answer("Телефон должен содержать 10–15 цифр. Повторите:")
        return
    await state.update_data(phone=clean)
    await state.set_state(LeadForm.waiting_service)
    await message.answer(templates.ASK_SERVICE, reply_markup=skip_keyboard())


@router.message(LeadForm.waiting_service, F.text)
async def process_service(message: types.Message, state: FSMContext):
    text = message.text.strip()
    service = "" if text == templates.SKIP_TEXT else text[:TEXT_MAX]
    await state.update_data(service=service)
    await state.set_state(LeadForm.waiting_comment)
    await message.answer(templates.ASK_COMMENT, reply_markup=skip_keyboard())


@router.message(LeadForm.waiting_comment, F.text)
async def process_comment(message: types.Message, state: FSMContext):
    raw = message.text.strip()
    comment = "" if raw in ("-", templates.SKIP_TEXT) else raw[:COMMENT_MAX]
    await state.update_data(comment=comment)

    data = await state.get_data()
    summary = templates.format_confirm(
        name=data["name"],
        phone=data["phone"],
        service=data.get("service", ""),
        comment=data.get("comment", ""),
    )

    settings = registry.get("settings")
    await state.set_state(LeadForm.confirm)
    await message.answer(
        summary,
        reply_markup=confirm_keyboard(message.from_user.id, settings.bot_secret),
    )


# ── Подтверждение / Отмена через inline ──

@router.callback_query(F.data.startswith("lead_confirm:"))
async def confirm_lead(callback: types.CallbackQuery, state: FSMContext):
    _, token = callback.data.split(":", 1)
    settings = registry.get("settings")

    if not verify_callback(
        f"{callback.from_user.id}:confirm", token, settings.bot_secret
    ):
        await callback.answer("Неверный токен.", show_alert=True)
        return

    await callback.answer()

    if await state.get_state() != LeadForm.confirm.state:
        logger.warning(f"User {callback.from_user.id} confirm out of state")
        return

    # Спам-контроль
    spam = registry.get("spam")
    if not await spam.is_allowed(callback.from_user.id):
        await callback.message.edit_text(templates.SPAM_TEXT)
        await state.clear()
        return

    data = await state.get_data()
    if not data or "name" not in data:
        await callback.message.edit_text("Данные утеряны. Начните заново: /start")
        await state.clear()
        return

    # Создаём LeadData и обрабатываем
    lead = LeadData(
        user_id=callback.from_user.id,
        username=data.get("username"),
        name=data["name"],
        phone=data["phone"],
        service=data.get("service"),
        comment=data.get("comment"),
    )

    try:
        lead_service = registry.get("lead_service")
        await lead_service.process_lead(lead)
        await callback.message.edit_text(templates.SUCCESS_TEXT)
    except Exception:
        logger.exception("Failed to process lead")
        await callback.message.edit_text(templates.ERROR_DB)
    finally:
        await state.clear()

    logger.info(f"Lead confirmed by user {callback.from_user.id}")


@router.callback_query(F.data.startswith("lead_cancel:"))
async def cancel_lead(callback: types.CallbackQuery, state: FSMContext):
    _, token = callback.data.split(":", 1)
    settings = registry.get("settings")

    if not verify_callback(
        f"{callback.from_user.id}:confirm", token, settings.bot_secret
    ):
        await callback.answer("Неверный токен.", show_alert=True)
        return

    await callback.answer()
    await state.clear()
    await callback.message.edit_text(templates.CANCEL_TEXT)
