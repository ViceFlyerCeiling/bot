"""Клавиатуры модуля заявок."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from core.security import sign_callback


def start_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Оставить заявку")]],
        resize_keyboard=True,
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚫 Отмена")]],
        resize_keyboard=True,
    )


def skip_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Пропустить")],
            [KeyboardButton(text="🚫 Отмена")],
        ],
        resize_keyboard=True,
    )


def confirm_keyboard(user_id: int, secret: str) -> InlineKeyboardMarkup:
    """Клавиатура подтверждения с HMAC-токеном."""
    token = sign_callback(f"{user_id}:confirm", secret)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить",
                    callback_data=f"lead_confirm:{token}",
                ),
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=f"lead_cancel:{token}",
                ),
            ]
        ]
    )
