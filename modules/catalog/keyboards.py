"""Клавиатуры каталога."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


def categories_keyboard(categories: list) -> InlineKeyboardMarkup:
    """Список категорий как inline-кнопки."""
    buttons = [
        [InlineKeyboardButton(text=name, callback_data=f"cat:{cat_id}:0")]
        for cat_id, name in categories
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def products_keyboard(
    category_id: int, page: int, total_pages: int, products: list
) -> InlineKeyboardMarkup:
    """Список товаров с пагинацией."""
    keyboard = []
    for prod_id, name, price in products:
        label = f"{name} - {price}" if price else name
        keyboard.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"prod:{category_id}:{page}:{prod_id}",
                )
            ]
        )

    # Навигация
    nav = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="⬅ Назад", callback_data=f"cat:{category_id}:{page - 1}"
            )
        )
    if page < total_pages - 1:
        nav.append(
            InlineKeyboardButton(
                text="Вперёд ➡", callback_data=f"cat:{category_id}:{page + 1}"
            )
        )
    if nav:
        keyboard.append(nav)

    keyboard.append(
        [InlineKeyboardButton(text="🏠 В категории", callback_data="back_to_cats")]
    )
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def product_detail_keyboard(
    category_id: int, page: int, prod_id: int
) -> InlineKeyboardMarkup:
    """Кнопки карточки товара."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🛒 Заказать",
                    callback_data=f"order:{category_id}:{page}:{prod_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔙 Назад к списку",
                    callback_data=f"cat:{category_id}:{page}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 В категории", callback_data="back_to_cats"
                )
            ],
        ]
    )


def cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚫 Отмена")]],
        resize_keyboard=True,
    )
