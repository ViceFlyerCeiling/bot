"""
Handlers модуля бронирования.
FSM: выбор услуги → выбор даты → выбор времени → имя → телефон → подтверждение.
"""

import re

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from core.logging_setup import get_logger
from core.registry import registry
from core.security import AdminFilter
from modules.booking import repository, templates
from modules.booking.keyboards import (
    cancel_keyboard,
    confirm_keyboard,
    dates_keyboard,
    services_keyboard,
    times_keyboard,
)
from modules.booking.states import BookingForm

logger = get_logger(__name__)

router = Router(name="booking")


# ── Валидация ──

def _validate_phone(raw: str) -> tuple[bool, str]:
    digits = re.sub(r"\D", "", raw)
    if not (10 <= len(digits) <= 15):
        return False, ""
    if len(digits) == 11 and digits.startswith(("7", "8")):
        return True, f"+7{digits[1:]}"
    return True, f"+{digits}"


# ── Начало записи ──

@router.message(Command("book"))
async def cmd_book(message: types.Message, state: FSMContext):
    """Начать запись на услугу."""
    await state.clear()
    services = await repository.get_services()
    if not services:
        await message.answer(templates.NO_SERVICES)
        return
    await state.set_state(BookingForm.choosing_service)
    await message.answer(
        templates.CHOOSE_SERVICE, reply_markup=services_keyboard(services)
    )


# ── Выбор услуги ──

@router.callback_query(F.data.startswith("bk_svc:"))
async def choose_service(callback: types.CallbackQuery, state: FSMContext):
    _, svc_id_str = callback.data.split(":")
    svc_id = int(svc_id_str)

    service = await repository.get_service(svc_id)
    if not service:
        await callback.answer("Услуга не найдена")
        return

    await state.update_data(
        service_id=svc_id,
        service_name=service[1],
        username=callback.from_user.username,
    )

    dates = await repository.get_available_dates(svc_id)
    if not dates:
        await callback.message.edit_text(templates.NO_DATES)
        return

    await state.set_state(BookingForm.choosing_date)
    await callback.message.edit_text(
        templates.CHOOSE_DATE, reply_markup=dates_keyboard(dates, svc_id)
    )


@router.callback_query(F.data == "bk_back_services")
async def back_to_services(callback: types.CallbackQuery, state: FSMContext):
    services = await repository.get_services()
    if not services:
        await callback.message.edit_text(templates.NO_SERVICES)
        return
    await state.set_state(BookingForm.choosing_service)
    await callback.message.edit_text(
        templates.CHOOSE_SERVICE, reply_markup=services_keyboard(services)
    )


# ── Выбор даты ──

@router.callback_query(F.data.startswith("bk_date:"))
async def choose_date(callback: types.CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    svc_id = int(parts[1])
    date = parts[2]

    await state.update_data(date=date)

    slots = await repository.get_available_slots(svc_id, date)
    if not slots:
        await callback.message.edit_text(templates.NO_SLOTS)
        return

    await state.set_state(BookingForm.choosing_time)
    await callback.message.edit_text(
        templates.CHOOSE_TIME, reply_markup=times_keyboard(slots, svc_id, date)
    )


# ── Выбор времени ──

@router.callback_query(F.data.startswith("bk_slot:"))
async def choose_time(callback: types.CallbackQuery, state: FSMContext):
    _, slot_id_str = callback.data.split(":")
    slot_id = int(slot_id_str)

    slot = await repository.get_slot(slot_id)
    if not slot or slot["is_booked"]:
        await callback.answer(templates.SLOT_TAKEN, show_alert=True)
        return

    await state.update_data(slot_id=slot_id, time=slot["time"])
    await state.set_state(BookingForm.waiting_name)
    await callback.message.answer(
        templates.ASK_NAME, reply_markup=cancel_keyboard()
    )
    await callback.message.delete()


# ── Имя ──

@router.message(BookingForm.waiting_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.text.strip() == "🚫 Отмена":
        await state.clear()
        await message.answer(
            templates.CANCEL_TEXT, reply_markup=types.ReplyKeyboardRemove()
        )
        return

    name = message.text.strip()[:100]
    if not name:
        await message.answer("Имя не может быть пустым. Повторите:")
        return
    await state.update_data(name=name)
    await state.set_state(BookingForm.waiting_phone)
    await message.answer(templates.ASK_PHONE, reply_markup=cancel_keyboard())


# ── Телефон ──

@router.message(BookingForm.waiting_phone, F.text)
async def process_phone(message: types.Message, state: FSMContext):
    if message.text.strip() == "🚫 Отмена":
        await state.clear()
        await message.answer(
            templates.CANCEL_TEXT, reply_markup=types.ReplyKeyboardRemove()
        )
        return

    valid, clean = _validate_phone(message.text)
    if not valid:
        await message.answer("Телефон должен содержать 10-15 цифр. Повторите:")
        return

    await state.update_data(phone=clean)
    data = await state.get_data()

    summary = templates.CONFIRM_TEXT.format(
        service=data.get("service_name", ""),
        date=data.get("date", ""),
        time=data.get("time", ""),
        name=data["name"],
        phone=data["phone"],
    )
    await state.set_state(BookingForm.confirm)
    await message.answer(
        summary,
        reply_markup=confirm_keyboard(),
    )


# ── Подтверждение ──

@router.callback_query(F.data == "bk_confirm")
async def confirm_booking(callback: types.CallbackQuery, state: FSMContext):
    if await state.get_state() != BookingForm.confirm.state:
        return

    data = await state.get_data()
    slot_id = data.get("slot_id")
    if not slot_id:
        await callback.message.edit_text("Данные утеряны. Начните заново: /book")
        await state.clear()
        return

    try:
        booking_id = await repository.book_slot(
            slot_id=slot_id,
            user_id=callback.from_user.id,
            name=data["name"],
            phone=data["phone"],
        )
    except ValueError:
        await callback.message.edit_text(templates.SLOT_TAKEN)
        await state.clear()
        return

    await callback.message.edit_text(
        templates.SUCCESS_TEXT.format(
            date=data.get("date", ""), time=data.get("time", "")
        )
    )
    await state.clear()

    # Уведомляем админов
    try:
        settings = registry.get("settings")
        bot = registry.get("bot")
        from modules.notifications.service import notify_admin

        text = (
            f"📋 Новая запись #{booking_id}\n"
            f"🔧 {data.get('service_name', '')}\n"
            f"📅 {data.get('date', '')} в {data.get('time', '')}\n"
            f"👤 {data['name']}\n"
            f"📞 {data['phone']}"
        )
        await notify_admin(bot, settings.admin_chat_ids, text)
    except Exception as e:
        logger.error(f"Failed to notify admins about booking: {e}")

    logger.info(f"Booking confirmed: #{booking_id} by user {callback.from_user.id}")


@router.callback_query(F.data == "bk_cancel")
async def cancel_booking_form(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(templates.CANCEL_TEXT)


# ── Мои записи ──

@router.message(Command("my_bookings"))
async def cmd_my_bookings(message: types.Message):
    bookings = await repository.get_user_bookings(message.from_user.id)
    if not bookings:
        await message.answer("У вас нет активных записей.")
        return

    lines = ["📋 Ваши записи:\n"]
    for b in bookings:
        lines.append(
            f"#{b['id']} — {b['service']}, {b['date']} в {b['time']}"
        )
    lines.append("\nДля отмены: /cancel_booking <номер>")
    await message.answer("\n".join(lines))


@router.message(Command("cancel_booking"))
async def cmd_cancel_booking(message: types.Message):
    try:
        _, bid_str = message.text.split(maxsplit=1)
        booking_id = int(bid_str.strip())
    except (ValueError, IndexError):
        await message.answer("Использование: /cancel_booking <номер записи>")
        return

    success = await repository.cancel_booking(booking_id)
    if success:
        await message.answer(
            templates.CANCEL_BOOKING_SUCCESS.format(booking_id=booking_id)
        )
    else:
        await message.answer(templates.CANCEL_BOOKING_NOT_FOUND)


# ── Админ: добавить услугу ──

@router.message(Command("add_service"))
async def cmd_add_service(message: types.Message):
    settings = registry.get("settings")
    if message.from_user.id not in settings.admin_chat_ids:
        return

    try:
        parts = message.text.split(maxsplit=2)
        name = parts[1]
        duration = int(parts[2]) if len(parts) > 2 else 60
    except (IndexError, ValueError):
        await message.answer(
            "Использование: /add_service <название> [длительность_минут]\n"
            "Пример: /add_service Стрижка 45"
        )
        return

    await repository.add_service(name, duration)
    await message.answer(
        templates.SERVICE_ADDED.format(name=name, duration=duration)
    )


# ── Админ: генерация слотов ──

@router.message(Command("generate_slots"))
async def cmd_generate_slots(message: types.Message):
    settings = registry.get("settings")
    if message.from_user.id not in settings.admin_chat_ids:
        return

    # Используем дефолтный конфиг
    config = {
        "days_ahead": 7,
        "work_hours": {"start": "10:00", "end": "19:00"},
        "slot_interval": 60,
        "days_off": [6, 7],
    }

    # TODO: загружать из config.yaml если есть
    count = await repository.generate_slots(config)
    await message.answer(
        templates.SLOTS_GENERATED.format(days=config["days_ahead"])
        + f"\nСоздано слотов: {count}"
    )
