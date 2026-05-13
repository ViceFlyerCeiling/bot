"""Клавиатуры модуля бронирования."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


def services_keyboard(services: list[tuple]) -> InlineKeyboardMarkup:
    """Список услуг: [(id, name, duration), ...]."""
    buttons = [
        [
            InlineKeyboardButton(
                text=f"{name} ({dur} мин)",
                callback_data=f"bk_svc:{svc_id}",
            )
        ]
        for svc_id, name, dur in services
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def dates_keyboard(dates: list[str], service_id: int) -> InlineKeyboardMarkup:
    """Кнопки с доступными датами."""
    buttons = [
        [
            InlineKeyboardButton(
                text=date, callback_data=f"bk_date:{service_id}:{date}"
            )
        ]
        for date in dates
    ]
    buttons.append(
        [InlineKeyboardButton(text="🔙 Назад", callback_data="bk_back_services")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def times_keyboard(
    slots: list[tuple], service_id: int, date: str
) -> InlineKeyboardMarkup:
    """Кнопки с доступными временами: [(slot_id, time_str), ...]."""
    buttons = [
        [
            InlineKeyboardButton(
                text=time_str, callback_data=f"bk_slot:{slot_id}"
            )
        ]
        for slot_id, time_str in slots
    ]
    buttons.append(
        [
            InlineKeyboardButton(
                text="🔙 Назад",
                callback_data=f"bk_svc:{service_id}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить", callback_data="bk_confirm"
                ),
                InlineKeyboardButton(
                    text="❌ Отмена", callback_data="bk_cancel"
                ),
            ]
        ]
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚫 Отмена")]],
        resize_keyboard=True,
    )
