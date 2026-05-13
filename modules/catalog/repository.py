"""
Catalog repository: CRUD для категорий и товаров.
"""

from typing import Optional

from core.db import get_db, retry_on_locked
from core.logging_setup import get_logger

logger = get_logger(__name__)


@retry_on_locked()
async def get_categories() -> list[tuple]:
    """Возвращает [(id, name), ...]."""
    db = await get_db()
    cursor = await db.execute("SELECT id, name FROM categories ORDER BY id")
    return await cursor.fetchall()


@retry_on_locked()
async def get_products(
    category_id: int, page: int, per_page: int
) -> tuple[list[tuple], int]:
    """Возвращает (products, total_count) для пагинации."""
    db = await get_db()

    # Total
    cursor = await db.execute(
        "SELECT COUNT(*) FROM products WHERE category_id=? AND is_active=1",
        (category_id,),
    )
    row = await cursor.fetchone()
    total = row[0] if row else 0

    # Page
    offset = page * per_page
    cursor = await db.execute(
        "SELECT id, name, price FROM products WHERE category_id=? AND is_active=1 ORDER BY id LIMIT ? OFFSET ?",
        (category_id, per_page, offset),
    )
    products = await cursor.fetchall()

    return products, total


@retry_on_locked()
async def get_product(product_id: int) -> Optional[dict]:
    """Возвращает полную информацию о товаре."""
    db = await get_db()
    cursor = await db.execute(
        "SELECT id, category_id, name, description, price, image_url FROM products WHERE id=?",
        (product_id,),
    )
    row = await cursor.fetchone()
    if not row:
        return None
    return {
        "id": row[0],
        "category_id": row[1],
        "name": row[2],
        "description": row[3],
        "price": row[4],
        "image_url": row[5],
    }


@retry_on_locked()
async def add_category(name: str) -> int:
    """Добавляет категорию, возвращает id."""
    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO categories (name) VALUES (?)", (name,)
    )
    await db.commit()
    return cursor.lastrowid


@retry_on_locked()
async def add_product(
    category_id: int,
    name: str,
    description: str = "",
    price: str = "",
    image_url: str = "",
) -> int:
    """Добавляет товар, возвращает id."""
    db = await get_db()
    cursor = await db.execute(
        "INSERT INTO products (category_id, name, description, price, image_url) VALUES (?, ?, ?, ?, ?)",
        (category_id, name, description, price, image_url),
    )
    await db.commit()
    logger.info(f"Product added: {name} (cat={category_id})")
    return cursor.lastrowid


@retry_on_locked()
async def category_exists(cat_id: int) -> bool:
    db = await get_db()
    cursor = await db.execute("SELECT 1 FROM categories WHERE id=?", (cat_id,))
    return await cursor.fetchone() is not None
