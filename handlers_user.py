import html
import asyncio
from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.exceptions import TelegramBadRequest

import database as db
import keyboards as kb
from config import ADMIN_IDS

router = Router()


class CheckoutState(StatesGroup):
    full_name = State()
    phone = State()
    address = State()


STATUS_LABELS = {
    "new": "🆕 Նոր պատվեր (սպասում է հաստատման)",
    "confirmed": "✅ Հաստատված է",
    "shipped": "🚚 Ուղարկված է",
    "cancelled": "❌ Չեղարկված է"
}


def parse_list(raw: str, default: str) -> list[str]:
    items = [x.strip() for x in raw.split(",") if x.strip()]
    return items if items else [default]


async def safe_send_html(message: Message, text: str, reply_markup=None):
    try:
        await message.answer(text, reply_markup=reply_markup, parse_mode="HTML")
    except TelegramBadRequest:
        await message.answer(text, reply_markup=reply_markup)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    text = (
        f"Բարի գալուստ <b>Moriah — Christian Art</b> ✝️\n\n"
        f"Այստեղ կարող եք ծանոթանալ մեր հավաքածուին, ընտրել գույնն ու չափսը և "
        f"մի քանի վայրկյանում ձևակերպել պատվեր։\n\n"
        f"Ընտրեք բաժինը ներքևի մենյուից 👇"
    )
    await message.answer(text, reply_markup=kb.main_menu, parse_mode="HTML")


@router.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"Քո Telegram ID-ն է՝ <code>{message.from_user.id}</code>", parse_mode="HTML")


@router.message(F.text == "❌ Չեղարկել")
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Գործողությունը չեղարկվեց։", reply_markup=kb.main_menu)


def format_product_caption(prod, selected_color: str) -> str:
    # prod from get_products_by_category:
    # 0:id, 1:name, 2:desc, 3:price, 4:colors, 5:sizes, 6:photo_id, 7:in_stock
    _, name, desc, price, colors_str, sizes_str, _, _ = prod
    return (
        f"<b>{html.escape(name)}</b>\n\n"
        f"{html.escape(desc)}\n\n"
        f"🎨 Ընտրված գույն՝ <b>{html.escape(selected_color)}</b> ({html.escape(colors_str)})\n"
        f"📏 Առկա չափսեր՝ <b>{html.escape(sizes_str)}</b>\n"
        f"💵 Գինը՝ <b>{price:,} ֏</b>\n\n"
        f"👇 <i>Նախ ընտրեք գույնը, ապա սեղմեք չափսի կոճակը՝ զամբյուղ ավելացնելու համար․</i>"
    )


async def send_category_catalog(message: Message, category: str):
    products = await db.get_products_by_category(category)
    if not products:
        await message.answer("Այս բաժնում դեռ առկա ապրանքներ չկան։ Շուտով կթարմացվի ✨")
        return

    prod = products[0]
    colors_list = parse_list(prod[4], "Ստանդարտ")
    sizes_list = parse_list(prod[5], "L")

    await message.answer_photo(
        photo=prod[6],
        caption=format_product_caption(prod, colors_list[0]),
        reply_markup=kb.product_card_kb(prod[0], colors_list, 0, sizes_list, 0, len(products), category),
        parse_mode="HTML"
    )


@router.message(F.text == "👕 Մայկաներ")
async def show_tshirts(message: Message):
    await send_category_catalog(message, "tshirt")


@router.message(F.text == "🧥 Հուդիներ")
async def show_hoodies(message: Message):
    await send_category_catalog(message, "hoodie")


@router.callback_query(F.data == "noop")
async def noop_cb(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data.startswith("pickcol:"))
async def pick_color_cb(callback: CallbackQuery):
    _, category, idx_str, col_idx_str = callback.data.split(":")
    idx = int(idx_str)
    col_idx = int(col_idx_str)

    products = await db.get_products_by_category(category)
    if not products:
        await callback.answer("Տեսականին թարմացվել է։")
        return

    idx = idx % len(products)
    prod = products[idx]
    colors_list = parse_list(prod[4], "Ստանդարտ")
    sizes_list = parse_list(prod[5], "L")

    if col_idx >= len(colors_list):
        col_idx = 0
    chosen_color = colors_list[col_idx]

    try:
        await callback.message.edit_caption(
            caption=format_product_caption(prod, chosen_color),
            reply_markup=kb.product_card_kb(prod[0], colors_list, col_idx, sizes_list, idx, len(products), category),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass

    await callback.answer(f"Ընտրվեց՝ {chosen_color}")


@router.callback_query(F.data.startswith("nav:"))
async def navigate_catalog(callback: CallbackQuery):
    _, category, idx_str = callback.data.split(":")
    idx = int(idx_str)
    products = await db.get_products_by_category(category)
    if not products:
        await callback.answer("Տեսականին թարմացվել է։")
        return

    idx = idx % len(products)
    prod = products[idx]
    colors_list = parse_list(prod[4], "Ստանդարտ")
    sizes_list = parse_list(prod[5], "L")

    media = InputMediaPhoto(
        media=prod[6],
        caption=format_product_caption(prod, colors_list[0]),
        parse_mode="HTML"
    )
    try:
        await callback.message.edit_media(
            media=media,
            reply_markup=kb.product_card_kb(prod[0], colors_list, 0, sizes_list, idx, len(products), category)
        )
    except TelegramBadRequest:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("addcart:"))
async def add_to_cart_cb(callback: CallbackQuery):
    _, prod_id_str, col_idx_str, size_idx_str = callback.data.split(":")
    prod_id = int(prod_id_str)
    col_idx = int(col_idx_str)
    size_idx = int(size_idx_str)

    # get_product returns:
    # 0:id, 1:category, 2:name, 3:description, 4:price, 5:colors, 6:sizes, 7:photo_id, 8:in_stock
    prod = await db.get_product(prod_id)
    if not prod or not prod[8]:
        await callback.answer("❌ Այս ապրանքն այլևս առկա չէ։", show_alert=True)
        return

    colors_list = parse_list(prod[5], "Ստանդարտ")
    sizes_list = parse_list(prod[6], "L")

    color = colors_list[col_idx] if col_idx < len(colors_list) else colors_list[0]
    size = sizes_list[size_idx] if size_idx < len(sizes_list) else sizes_list[0]

    await db.add_to_cart(callback.from_user.id, prod_id, color, size)
    await callback.answer(f"✅ Ավելացվեց զամբյուղում ({color}, {size})", show_alert=False)


def build_cart_view(items: list) -> str:
    lines = ["🛒 <b>Ձեր զամբյուղը․</b>\n"]
    total = 0
    for idx, (_, name, price, color, size, qty) in enumerate(items, 1):
        subtotal = price * qty
        total += subtotal
        lines.append(f"{idx}. <b>{html.escape(name)}</b> [{html.escape(color)}, {html.escape(size)}] × {qty} = {subtotal:,} ֏")
    lines.append(f"\n💰 <b>Ընդհանուր՝ {total:,} ֏</b>")
    return "\n".join(lines)


@router.message(F.text == "🛒 Զամբյուղ")
async def show_cart(message: Message):
    items = await db.get_cart(message.from_user.id)
    if not items:
        await message.answer("Ձեր զամբյուղը դատարկ է 🛒")
        return

    await message.answer(build_cart_view(items), reply_markup=kb.cart_kb(items), parse_mode="HTML")


@router.callback_query(F.data.startswith("qtycart:"))
async def change_cart_qty_cb(callback: CallbackQuery):
    _, cart_id_str, action = callback.data.split(":")
    cart_id = int(cart_id_str)
    delta = 1 if action == "inc" else -1
    await db.change_cart_qty(cart_id, callback.from_user.id, delta)
    items = await db.get_cart(callback.from_user.id)
    if not items:
        await callback.message.edit_text("Ձեր զամբյուղը դատարկ է 🛒")
    else:
        await callback.message.edit_text(build_cart_view(items), reply_markup=kb.cart_kb(items), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("delcart:"))
async def del_cart_item_cb(callback: CallbackQuery):
    cart_id = int(callback.data.split(":")[1])
    await db.remove_cart_item(cart_id, callback.from_user.id)
    items = await db.get_cart(callback.from_user.id)
    if not items:
        await callback.message.edit_text("Ձեր զամբյուղը դատարկ է 🛒")
    else:
        await callback.message.edit_text(build_cart_view(items), reply_markup=kb.cart_kb(items), parse_mode="HTML")
    await callback.answer("Հեռացվեց զամբյուղից")


@router.callback_query(F.data == "clear_cart")
async def clear_cart_cb(callback: CallbackQuery):
    await db.clear_cart(callback.from_user.id)
    await callback.message.edit_text("Զամբյուղը դատարկվեց 🗑")
    await callback.answer()


@router.callback_query(F.data == "checkout")
async def start_checkout(callback: CallbackQuery, state: FSMContext):
    items = await db.get_cart(callback.from_user.id)
    if not items:
        await callback.answer("Զամբյուղը դատարկ է։", show_alert=True)
        return

    await state.set_state(CheckoutState.full_name)
    await callback.message.answer(
        "📝 <b>Պատվերի ձևակերպում (Քայլ 1/3)</b>\n\nԳրեք ձեր <b>Անուն և Ազգանունը</b>․",
        reply_markup=kb.cancel_kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(CheckoutState.full_name, F.text)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text.strip())
    await state.set_state(CheckoutState.phone)
    await message.answer(
        "📞 <b>Քայլ 2/3</b>\n\nՄուտքագրեք ձեր <b>հեռախոսահամարը</b> կամ սեղմեք ներքևի կոճակը․",
        reply_markup=kb.phone_kb,
        parse_mode="HTML"
    )


@router.message(CheckoutState.full_name)
async def process_name_invalid(message: Message):
    await message.answer("Խնդրում եմ գրել ձեր Անուն և Ազգանունը տեքստով․")


@router.message(CheckoutState.phone, F.contact | F.text)
async def process_phone(message: Message, state: FSMContext):
    phone = message.contact.phone_number if message.contact else message.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(CheckoutState.address)
    await message.answer(
        "📍 <b>Քայլ 3/3</b>\n\nԳրեք առաքման <b>հասցեն</b> (քաղաք/մարզ, փողոց, շենք) և ցանկացած մեկնաբանություն․",
        reply_markup=kb.cancel_kb,
        parse_mode="HTML"
    )


@router.message(CheckoutState.phone)
async def process_phone_invalid(message: Message):
    await message.answer("Խնդրում եմ մուտքագրել հեռախոսահամար կամ սեղմել կոճակը․")


@router.message(CheckoutState.address, F.text)
async def process_address(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    items = await db.get_cart(message.from_user.id)
    if not items:
        await state.clear()
        await message.answer("Զամբյուղը դատարկ է կամ ապրանքները վերջացել են։", reply_markup=kb.main_menu)
        return

    item_lines = []
    total = 0
    for _, name, price, color, size, qty in items:
        subtotal = price * qty
        total += subtotal
        item_lines.append(f"• {html.escape(name)} [{html.escape(color)}, Չափս՝ {html.escape(size)}] × {qty} — {subtotal:,} ֏")

    items_text = "\n".join(item_lines)
    username = f"@{message.from_user.username}" if message.from_user.username else "Չունի username"
    safe_name = html.escape(data["full_name"])
    safe_phone = html.escape(data["phone"])
    safe_address = html.escape(message.text.strip())

    order_id = await db.create_order(
        user_id=message.from_user.id,
        username=username,
        full_name=data["full_name"],
        phone=data["phone"],
        address=message.text.strip(),
        items_text=items_text,
        total_price=total
    )

    await db.clear_cart(message.from_user.id)
    await state.clear()

    await message.answer(
        f"✅ <b>Շնորհակալություն, {safe_name}։</b>\n\n"
        f"Ձեր <b>#{order_id}</b> պատվերը գրանցված է։\n"
        f"Մեր մենեջերը շուտով կապ կհաստատի ձեզ հետ՝ պատվերը հաստատելու համար։",
        reply_markup=kb.main_menu,
        parse_mode="HTML"
    )

    admin_msg = (
        f"🔔 <b>ՆՈՐ ՊԱՏՎԵՐ #{order_id}</b>\n\n"
        f"👤 Հաճախորդ՝ <b>{safe_name}</b> ({username})\n"
        f"📞 Հեռ․՝ <code>{safe_phone}</code>\n"
        f"📍 Հասցե՝ {safe_address}\n\n"
        f"🛍 <b>Ապրանքներ՝</b>\n{items_text}\n\n"
        f"💰 <b>Ընդհանուր գումար՝ {total:,} ֏</b>\n\n"
        f"📌 <b>Կարգավիճակ՝ 🆕 ՆՈՐ</b>"
    )

    tasks = [
        bot.send_message(admin_id, admin_msg, reply_markup=kb.admin_order_kb(order_id), parse_mode="HTML")
        for admin_id in ADMIN_IDS
    ]
    await asyncio.gather(*tasks, return_exceptions=True)


@router.message(CheckoutState.address)
async def process_address_invalid(message: Message):
    await message.answer("Խնդրում եմ գրել առաքման հասցեն տեքստով․")


@router.message(F.text == "📦 Իմ պատվերները")
async def my_orders(message: Message):
    orders = await db.get_user_orders(message.from_user.id)
    if not orders:
        await message.answer("Դուք դեռ պատվերներ չունեք։")
        return

    text_blocks = ["📦 <b>Ձեր վերջին պատվերները․</b>\n"]
    for oid, items_txt, total, status, created_at in orders:
        st_label = STATUS_LABELS.get(status, status)
        date_str = created_at[:10] if created_at else ""
        text_blocks.append(
            f"━━━━━━━━━━━━━━\n"
            f"🆔 Պատվեր <b>#{oid}</b> ({date_str})\n"
            f"{items_txt}\n"
            f"💰 Գումար՝ <b>{total:,} ֏</b>\n"
            f"📌 Կարգավիճակ՝ {st_label}"
        )
    await safe_send_html(message, "\n".join(text_blocks))


@router.message(F.text == "🚚 Առաքում և վճարում")
async def delivery_info(message: Message):
    info = await db.get_setting("delivery_info")
    await safe_send_html(message, info)


@router.message(F.text == "✝️ Մեր մասին / Կապ")
async def contact_info(message: Message):
    info = await db.get_setting("contact_info")
    await safe_send_html(message, info)
