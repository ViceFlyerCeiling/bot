"""
Handlers каталога: навигация, карточки товаров, админские команды.
НЕ лезет в БД напрямую — только через repository.
"""

import aiosqlite
from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from core.logging_setup import get_logger
from core.registry import registry
from core.security import AdminFilter
from modules.catalog import repository, templates
from modules.catalog.keyboards import (
    cancel_keyboard,
    categories_keyboard,
    product_detail_keyboard,
    products_keyboard,
)
from modules.catalog.states import AddProduct
from modules.leads.states import LeadForm

logger = get_logger(__name__)

router = Router(name="catalog")
admin_router = Router(name="catalog_admin")


# ── Навигация ──

@router.callback_query(F.data == "back_to_cats")
async def back_to_categories(callback: types.CallbackQuery):
    cats = await repository.get_categories()
    if not cats:
        await callback.message.edit_text(templates.NO_CATEGORIES)
        return
    await callback.message.edit_text(
        templates.WELCOME, reply_markup=categories_keyboard(cats)
    )


@router.callback_query(F.data.startswith("cat:"))
async def view_category(callback: types.CallbackQuery):
    _, cat_id_str, page_str = callback.data.split(":")
    cat_id, page = int(cat_id_str), int(page_str)

    settings = registry.get("settings")
    per_page = settings.items_per_page

    products, total = await repository.get_products(cat_id, page, per_page)
    total_pages = max(1, (total + per_page - 1) // per_page)

    if page >= total_pages:
        page = 0
        products, total = await repository.get_products(cat_id, page, per_page)

    if not products:
        await callback.message.edit_text(templates.NO_PRODUCTS)
        return

    await callback.message.edit_text(
        f"Товары (страница {page + 1}/{total_pages}):",
        reply_markup=products_keyboard(cat_id, page, total_pages, products),
    )


@router.callback_query(F.data.startswith("prod:"))
async def view_product(callback: types.CallbackQuery):
    _, cat_id_str, page_str, prod_id_str = callback.data.split(":")
    cat_id, page, prod_id = int(cat_id_str), int(page_str), int(prod_id_str)

    product = await repository.get_product(prod_id)
    if not product:
        await callback.answer(templates.PRODUCT_NOT_FOUND)
        return

    text = f"<b>{product['name']}</b>\n"
    if product["price"]:
        text += f"Цена: {product['price']}\n"
    if product["description"]:
        text += f"\n{product['description']}"

    markup = product_detail_keyboard(cat_id, page, prod_id)

    if product["image_url"]:
        try:
            await callback.message.answer_photo(
                photo=product["image_url"],
                caption=text,
                reply_markup=markup,
                parse_mode="HTML",
            )
            await callback.message.delete()
        except Exception:
            await callback.message.edit_text(
                text, reply_markup=markup, parse_mode="HTML"
            )
    else:
        await callback.message.edit_text(
            text, reply_markup=markup, parse_mode="HTML"
        )


@router.callback_query(F.data.startswith("order:"))
async def order_product(callback: types.CallbackQuery, state: FSMContext):
    """Переход к форме заявки из карточки товара."""
    _, cat_id_str, page_str, prod_id_str = callback.data.split(":")
    prod_id = int(prod_id_str)

    product = await repository.get_product(prod_id)
    if not product:
        await callback.answer(templates.PRODUCT_NOT_FOUND)
        return

    # Предзаполняем услугу названием товара
    await state.update_data(
        service=product["name"],
        username=callback.from_user.username,
    )
    await state.set_state(LeadForm.waiting_name)

    from modules.leads import templates as lead_tmpl
    from modules.leads.keyboards import cancel_keyboard as lead_cancel

    await callback.message.answer(
        f"Вы выбрали: {product['name']}\n{lead_tmpl.ASK_NAME}",
        reply_markup=lead_cancel(),
    )
    await callback.message.delete()


# ── Админские команды ──

@admin_router.message(Command("add_category"))
async def cmd_add_category(message: types.Message):
    try:
        _, name = message.text.split(maxsplit=1)
        name = name.strip()
        if not name:
            raise ValueError
    except (ValueError, TypeError):
        await message.answer("Использование: /add_category Название")
        return

    try:
        await repository.add_category(name)
        await message.answer(templates.CATEGORY_ADDED.format(name=name))
    except aiosqlite.IntegrityError:
        await message.answer(templates.CATEGORY_EXISTS)


@admin_router.message(Command("add_product"))
async def cmd_add_product(message: types.Message, state: FSMContext):
    cats = await repository.get_categories()
    if not cats:
        await message.answer("Сначала добавьте категорию: /add_category Название")
        return
    cat_list = "\n".join([f"{cid}: {name}" for cid, name in cats])
    await message.answer(f"Выберите ID категории:\n{cat_list}")
    await state.set_state(AddProduct.waiting_for_category)


@admin_router.message(AddProduct.waiting_for_category, F.text)
async def add_product_category(message: types.Message, state: FSMContext):
    try:
        cat_id = int(message.text.strip())
    except ValueError:
        await message.answer("Введите числовой ID категории.")
        return
    if not await repository.category_exists(cat_id):
        await message.answer("Такой категории нет. Повторите:")
        return
    await state.update_data(cat_id=cat_id)
    await state.set_state(AddProduct.waiting_for_name)
    await message.answer("Название товара:")


@admin_router.message(AddProduct.waiting_for_name, F.text)
async def add_product_name(message: types.Message, state: FSMContext):
    name = message.text.strip()
    if not name or len(name) > 100:
        await message.answer("Название: от 1 до 100 символов.")
        return
    await state.update_data(name=name)
    await state.set_state(AddProduct.waiting_for_description)
    await message.answer("Описание (или «-» для пропуска):")


@admin_router.message(AddProduct.waiting_for_description, F.text)
async def add_product_desc(message: types.Message, state: FSMContext):
    desc = message.text.strip()
    await state.update_data(description="" if desc == "-" else desc)
    await state.set_state(AddProduct.waiting_for_price)
    await message.answer("Цена (или «-» для пропуска):")


@admin_router.message(AddProduct.waiting_for_price, F.text)
async def add_product_price(message: types.Message, state: FSMContext):
    price = message.text.strip()
    await state.update_data(price="" if price == "-" else price)
    await state.set_state(AddProduct.waiting_for_image)
    await message.answer("Ссылка на изображение или file_id (или «-»):")


@admin_router.message(AddProduct.waiting_for_image, F.text)
async def add_product_image(message: types.Message, state: FSMContext):
    image = message.text.strip()
    await state.update_data(image_url="" if image == "-" else image)

    data = await state.get_data()
    summary = (
        f"Категория: {data['cat_id']}\n"
        f"Название: {data['name']}\n"
        f"Описание: {data.get('description') or '—'}\n"
        f"Цена: {data.get('price') or '—'}\n"
        f"Изображение: {data.get('image_url') or '—'}"
    )
    await state.set_state(AddProduct.confirmation)
    await message.answer(
        f"Проверьте данные:\n{summary}\n\nПодтвердить? (да/нет)",
        reply_markup=cancel_keyboard(),
    )


@admin_router.message(AddProduct.confirmation, F.text)
async def add_product_confirm(message: types.Message, state: FSMContext):
    if message.text.lower() in ("да", "yes", "подтвердить"):
        data = await state.get_data()
        try:
            prod_id = await repository.add_product(
                category_id=data["cat_id"],
                name=data["name"],
                description=data.get("description", ""),
                price=data.get("price", ""),
                image_url=data.get("image_url", ""),
            )
            await message.answer(
                templates.PRODUCT_ADDED.format(name=data["name"]),
                reply_markup=types.ReplyKeyboardRemove(),
            )
        except Exception as e:
            logger.exception("Failed to add product")
            await message.answer(f"❌ Ошибка: {e}")
    else:
        await message.answer("Отменено.", reply_markup=types.ReplyKeyboardRemove())

    await state.clear()


@admin_router.message(Command("stats"))
async def cmd_stats(message: types.Message):
    """Статистика каталога."""
    from core.db import get_db

    db = await get_db()
    cats = await db.execute("SELECT COUNT(*) FROM categories")
    prods = await db.execute("SELECT COUNT(*) FROM products WHERE is_active=1")
    cat_count = (await cats.fetchone())[0]
    prod_count = (await prods.fetchone())[0]

    # Заявки если модуль leads включён
    try:
        leads_cursor = await db.execute("SELECT COUNT(*) FROM leads")
        leads_total = (await leads_cursor.fetchone())[0]
        leads_new = await db.execute(
            "SELECT COUNT(*) FROM leads WHERE status='new'"
        )
        leads_new_count = (await leads_new.fetchone())[0]
        leads_text = f"\n📋 Заявки: {leads_total} (новых: {leads_new_count})"
    except Exception:
        leads_text = ""

    await message.answer(
        f"📊 Статистика:\n"
        f"📁 Категорий: {cat_count}\n"
        f"📦 Товаров: {prod_count}"
        f"{leads_text}"
    )


@admin_router.message(Command("health"))
async def cmd_health(message: types.Message):
    """Проверка состояния."""
    from core.db import get_db

    msg = "✅ Bot is healthy\n"
    try:
        db = await get_db()
        await db.execute("SELECT 1")
        msg += "Database: connected\n"
    except Exception:
        msg += "Database: disconnected\n"

    if registry.has("redis"):
        try:
            redis = registry.get("redis")
            await redis.ping()
            msg += "Redis: connected\n"
        except Exception:
            msg += "Redis: disconnected\n"
    else:
        msg += "Redis: not configured\n"

    await message.answer(msg)


# Применяем AdminFilter к admin_router
def setup_admin_filter(admin_ids: list[int]):
    """Вызывается из lifecycle при startup."""
    admin_router.message.filter(AdminFilter(admin_ids))
