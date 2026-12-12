import aiosqlite
from typing import Optional
from config import DB_PATH

_db: Optional[aiosqlite.Connection] = None
_settings_cache: dict[str, str] = {}


async def get_db() -> aiosqlite.Connection:
    """Վերադարձնում է արդեն բացված մեկ ընդհանուր կապը (առավելագույն արագության համար)"""
    global _db
    if _db is None:
        _db = await aiosqlite.connect(DB_PATH)
        await _db.execute("PRAGMA journal_mode=WAL;")
        await _db.execute("PRAGMA synchronous=NORMAL;")
        await _db.execute("PRAGMA cache_size=-64000;")
        await _db.execute("PRAGMA temp_store=MEMORY;")
        await _db.execute("PRAGMA foreign_keys=ON;")
    return _db


async def close_db():
    global _db
    if _db is not None:
        await _db.close()
        _db = None


async def init_db():
    db = await get_db()

    await db.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price INTEGER NOT NULL,
            colors TEXT NOT NULL,
            sizes TEXT NOT NULL,
            photo_id TEXT NOT NULL,
            in_stock INTEGER DEFAULT 1
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            color TEXT NOT NULL,
            size TEXT NOT NULL,
            quantity INTEGER DEFAULT 1,
            FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            items_text TEXT NOT NULL,
            total_price INTEGER NOT NULL,
            status TEXT DEFAULT 'new',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    await db.execute("CREATE INDEX IF NOT EXISTS idx_products_cat_stock ON products(category, in_stock);")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_cart_user ON cart(user_id);")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);")

    defaults = {
        "delivery_info": (
            "🚚 <b>Առաքում և վճարում</b>\n\n"
            "• Առաքումը գործում է Երևանում և ՀՀ մարզերում։\n"
            "• Պատվերը ձևակերպելուց հետո մեր մենեջերը կապ կհաստատի ձեզ հետ՝ "
            "առաքման ժամը և վճարման մանրամասները հաստատելու համար։"
        ),
        "contact_info": (
            "✝️ <b>Moriah — Christian Art</b>\n\n"
            "Հարցերի կամ անհատական խորհրդատվության համար կարող եք գրել մեզ․\n"
            "• Instagram: @__moriaahh\n"
            "• Telegram մենեջեր՝ գրեք այստեղ կամ կապվեք նշված էջով։"
        )
    }
    for k, v in defaults.items():
        await db.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    await db.commit()

    async with db.execute("SELECT key, value FROM settings") as cursor:
        rows = await cursor.fetchall()
        _settings_cache.clear()
        for k, v in rows:
            _settings_cache[k] = v


async def get_setting(key: str) -> str:
    if key in _settings_cache:
        return _settings_cache[key]
    db = await get_db()
    async with db.execute("SELECT value FROM settings WHERE key = ?", (key,)) as cursor:
        row = await cursor.fetchone()
        val = row[0] if row else ""
        _settings_cache[key] = val
        return val


async def set_setting(key: str, value: str):
    db = await get_db()
    await db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    await db.commit()
    _settings_cache[key] = value


async def add_product(category: str, name: str, description: str, price: int, colors: str, sizes: str, photo_id: str):
    db = await get_db()
    await db.execute(
        "INSERT INTO products (category, name, description, price, colors, sizes, photo_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (category, name, description, price, colors, sizes, photo_id)
    )
    await db.commit()


async def get_products_by_category(category: str, only_in_stock: bool = True):
    db = await get_db()
    query = "SELECT id, name, description, price, colors, sizes, photo_id, in_stock FROM products WHERE category = ?"
    if only_in_stock:
        query += " AND in_stock = 1"
    query += " ORDER BY id DESC"
    async with db.execute(query, (category,)) as cursor:
        return await cursor.fetchall()


async def get_all_products():
    db = await get_db()
    async with db.execute("SELECT id, category, name, price, colors, in_stock FROM products ORDER BY id DESC") as cursor:
        return await cursor.fetchall()


async def get_product(product_id: int):
    db = await get_db()
    async with db.execute(
        "SELECT id, category, name, description, price, colors, sizes, photo_id, in_stock FROM products WHERE id = ?",
        (product_id,)
    ) as cursor:
        return await cursor.fetchone()


async def toggle_product_stock(product_id: int):
    db = await get_db()
    await db.execute("UPDATE products SET in_stock = 1 - in_stock WHERE id = ?", (product_id,))
    await db.commit()


async def update_product_price(product_id: int, new_price: int):
    db = await get_db()
    await db.execute("UPDATE products SET price = ? WHERE id = ?", (new_price, product_id))
    await db.commit()


async def delete_product(product_id: int):
    db = await get_db()
    await db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    await db.commit()


async def add_to_cart(user_id: int, product_id: int, color: str, size: str):
    db = await get_db()
    async with db.execute(
        "SELECT id FROM cart WHERE user_id = ? AND product_id = ? AND color = ? AND size = ?",
        (user_id, product_id, color, size)
    ) as cursor:
        row = await cursor.fetchone()
    if row:
        await db.execute("UPDATE cart SET quantity = quantity + 1 WHERE id = ?", (row[0],))
    else:
        await db.execute(
            "INSERT INTO cart (user_id, product_id, color, size, quantity) VALUES (?, ?, ?, ?, 1)",
            (user_id, product_id, color, size)
        )
    await db.commit()


async def change_cart_qty(cart_id: int, user_id: int, delta: int):
    db = await get_db()
    async with db.execute("SELECT quantity FROM cart WHERE id = ? AND user_id = ?", (cart_id, user_id)) as cursor:
        row = await cursor.fetchone()
    if not row:
        return
    new_qty = row[0] + delta
    if new_qty <= 0:
        await db.execute("DELETE FROM cart WHERE id = ? AND user_id = ?", (cart_id, user_id))
    else:
        await db.execute("UPDATE cart SET quantity = ? WHERE id = ? AND user_id = ?", (new_qty, cart_id, user_id))
    await db.commit()


async def get_cart(user_id: int):
    """
    Վերադարձնում է զամբյուղի ապրանքները։
    Եթե ապրանքը այլևս առկա չէ (in_stock=0 կամ ջնջված է), այն չի երևում։
    """
    db = await get_db()
    async with db.execute("""
        SELECT c.id, p.name, p.price, c.color, c.size, c.quantity
        FROM cart c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = ? AND p.in_stock = 1
        ORDER BY c.id ASC
    """, (user_id,)) as cursor:
        return await cursor.fetchall()


async def remove_cart_item(cart_id: int, user_id: int):
    db = await get_db()
    await db.execute("DELETE FROM cart WHERE id = ? AND user_id = ?", (cart_id, user_id))
    await db.commit()


async def clear_cart(user_id: int):
    db = await get_db()
    await db.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
    await db.commit()


async def create_order(user_id: int, username: str, full_name: str, phone: str, address: str, items_text: str, total_price: int):
    db = await get_db()
    cursor = await db.execute(
        """INSERT INTO orders (user_id, username, full_name, phone, address, items_text, total_price)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (user_id, username, full_name, phone, address, items_text, total_price)
    )
    order_id = cursor.lastrowid
    await db.commit()
    return order_id


async def get_user_orders(user_id: int):
    db = await get_db()
    async with db.execute(
        "SELECT id, items_text, total_price, status, created_at FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 10",
        (user_id,)
    ) as cursor:
        return await cursor.fetchall()


async def get_order(order_id: int):
    db = await get_db()
    async with db.execute(
        "SELECT id, user_id, username, full_name, phone, address, items_text, total_price, status FROM orders WHERE id = ?",
        (order_id,)
    ) as cursor:
        return await cursor.fetchone()


async def update_order_status(order_id: int, status: str):
    db = await get_db()
    await db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    await db.commit()


async def get_stats():
    db = await get_db()
    async with db.execute("SELECT COUNT(*), COALESCE(SUM(total_price), 0) FROM orders WHERE status != 'cancelled'") as cur:
        orders_count, total_revenue = await cur.fetchone()
    async with db.execute("SELECT COUNT(*) FROM orders WHERE status = 'new'") as cur:
        (new_orders,) = await cur.fetchone()
    async with db.execute("SELECT COUNT(*) FROM products WHERE in_stock = 1") as cur:
        (active_products,) = await cur.fetchone()
    return orders_count, total_revenue, new_orders, active_products
