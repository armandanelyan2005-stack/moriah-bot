import html
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.exceptions import TelegramBadRequest

import database as db
import keyboards as kb
from config import ADMIN_IDS

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


class AdminAddProduct(StatesGroup):
    category = State()
    photo = State()
    name = State()
    description = State()
    price = State()
    colors = State()
    sizes = State()


class AdminEditPrice(StatesGroup):
    product_id = State()
    new_price = State()


class AdminEditSetting(StatesGroup):
    key = State()
    value = State()


STATUS_BADGES = {
    "new": "🆕 ՆՈՐ",
    "confirmed": "✅ ՀԱՍՏԱՏՎԱԾ",
    "shipped": "🚚 ՈՒՂԱՐԿՎԱԾ",
    "cancelled": "❌ ՉԵՂԱՐԿՎԱԾ",
}


def build_admin_order_text(order) -> str:
    """
    order = (id, user_id, username, full_name, phone, address, items_text, total_price, status)
    """
    oid, user_id, username, full_name, phone, address, items_text, total_price, status = order
    safe_name = html.escape(full_name or "")
    safe_phone = html.escape(phone or "")
    safe_address = html.escape(address or "")
    uname = username or "—"
    badge = STATUS_BADGES.get(status, status)

    return (
        f"🔔 <b>ՊԱՏՎԵՐ #{oid}</b>\n\n"
        f"👤 Հաճախորդ՝ <b>{safe_name}</b> ({uname})\n"
        f"📞 Հեռ․՝ <code>{safe_phone}</code>\n"
        f"📍 Հասցե՝ {safe_address}\n\n"
        f"🛍 <b>Ապրանքներ՝</b>\n{items_text}\n\n"
        f"💰 <b>Ընդհանուր գումար՝ {total_price:,} ֏</b>\n\n"
        f"📌 <b>Կարգավիճակ՝ {badge}</b>"
    )


@router.message(Command("admin"))
async def open_admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer(
        "⚙️ <b>Moriah — Ադմին Պանել</b>\n\nԸնտրեք գործողությունը․",
        reply_markup=kb.admin_menu_kb,
        parse_mode="HTML"
    )


@router.callback_query(F.data == "adm_stats")
async def adm_show_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    orders_count, total_revenue, new_orders, active_products = await db.get_stats()
    text = (
        f"📊 <b>Խանութի վիճակագրություն</b>\n\n"
        f"🛍 Ակտիվ ապրանքներ՝ <b>{active_products}</b>\n"
        f"🆕 Նոր (չհաստատված) պատվերներ՝ <b>{new_orders}</b>\n"
        f"📦 Ընդհանուր պատվերներ (առանց չեղարկվածների)՝ <b>{orders_count}</b>\n"
        f"💰 Ընդհանուր շրջանառություն՝ <b>{total_revenue:,} ֏</b>"
    )
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm_add_prod")
async def adm_start_add(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminAddProduct.category)
    await callback.message.answer("1/7․ Ընտրեք ապրանքի տեսակը․", reply_markup=kb.admin_category_kb())
    await callback.answer()


@router.callback_query(AdminAddProduct.category, F.data.startswith("adm_cat:"))
async def adm_pick_cat(callback: CallbackQuery, state: FSMContext):
    cat = callback.data.split(":")[1]
    await state.update_data(category=cat)
    await state.set_state(AdminAddProduct.photo)
    await callback.message.answer(
        "2/7․ Ուղարկեք ապրանքի <b>նկարը</b> (որպես ֆոտո)․",
        reply_markup=kb.cancel_kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminAddProduct.photo, F.photo)
async def adm_get_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    await state.update_data(photo_id=photo_id)
    await state.set_state(AdminAddProduct.name)
    await message.answer(
        "3/7․ Գրեք ապրանքի <b>անունը</b> (օրինակ՝ <i>Hoodie — Psalm 37:5</i>)․",
        parse_mode="HTML"
    )


@router.message(AdminAddProduct.photo)
async def adm_get_photo_invalid(message: Message):
    await message.answer("Խնդրում եմ ուղարկել ապրանքի <b>նկարը</b> (որպես ֆոտո)․", parse_mode="HTML")


@router.message(AdminAddProduct.name, F.text)
async def adm_get_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AdminAddProduct.description)
    await message.answer("4/7․ Գրեք <b>նկարագրությունը</b> (դիզայնը, կտորը, մանրամասները)․", parse_mode="HTML")


@router.message(AdminAddProduct.description, F.text)
async def adm_get_desc(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AdminAddProduct.price)
    await message.answer("5/7․ Գրեք <b>գինը</b> միայն թվով (օրինակ՝ <code>18000</code>)․", parse_mode="HTML")


@router.message(AdminAddProduct.price, F.text)
async def adm_get_price(message: Message, state: FSMContext):
    clean_price = message.text.strip().replace(" ", "").replace(",", "")
    if not clean_price.isdigit():
        await message.answer("Խնդրում եմ գրել միայն թիվ (օրինակ՝ 18000)․")
        return
    await state.update_data(price=int(clean_price))
    await state.set_state(AdminAddProduct.colors)
    await message.answer(
        "6/7․ Գրեք <b>գույները</b> ստորակետով (օրինակ՝ <code>Սև, Շագանակագույն, Բորդո</code>)․",
        parse_mode="HTML"
    )


@router.message(AdminAddProduct.colors, F.text)
async def adm_get_colors(message: Message, state: FSMContext):
    colors = ",".join([c.strip() for c in message.text.split(",") if c.strip()])
    await state.update_data(colors=colors or "Ստանդարտ")
    await state.set_state(AdminAddProduct.sizes)
    await message.answer(
        "7/7․ Գրեք առկա <b>չափսերը</b> ստորակետով (օրինակ՝ <code>S, M, L, XL</code>)․",
        parse_mode="HTML"
    )


@router.message(AdminAddProduct.sizes, F.text)
async def adm_get_sizes(message: Message, state: FSMContext):
    data = await state.get_data()
    sizes = ",".join([s.strip().upper() for s in message.text.split(",") if s.strip()]) or "L"
    await db.add_product(
        category=data["category"],
        name=data["name"],
        description=data["description"],
        price=data["price"],
        colors=data["colors"],
        sizes=sizes,
        photo_id=data["photo_id"]
    )
    await state.clear()
    await message.answer(
        f"✅ <b>Ապրանքը հաջողությամբ ավելացվեց կատալոգում։</b>\n\n"
        f"Անուն՝ {html.escape(data['name'])}\n"
        f"Գույներ՝ {html.escape(data['colors'])}\n"
        f"Չափսեր՝ {html.escape(sizes)}\n"
        f"Գին՝ {data['price']:,} ֏",
        reply_markup=kb.main_menu,
        parse_mode="HTML"
    )


@router.callback_query(F.data == "adm_list_prod")
async def adm_list_products(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    products = await db.get_all_products()
    if not products:
        await callback.message.answer("Կատալոգում դեռ ապրանքներ չկան։")
        await callback.answer()
        return

    builder = InlineKeyboardBuilder()
    for pid, cat, name, price, colors, in_stock in products:
        status_icon = "🟢" if in_stock else "🔴"
        cat_icon = "👕" if cat == "tshirt" else "🧥"
        # Telegram button text practical limit ~64 chars — truncate to avoid broken keyboards
        short_name = (name[:28] + "…") if len(name) > 28 else name
        short_colors = (colors[:18] + "…") if len(colors) > 18 else colors
        btn_text = f"{status_icon} {cat_icon} {short_name} [{short_colors}] — {price:,} ֏"
        builder.row(InlineKeyboardButton(
            text=btn_text,
            callback_data=f"adm_item:{pid}"
        ))
    await callback.message.answer(
        "📋 <b>Ընտրեք ապրանքը՝ խմբագրելու համար․</b>",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_item:"))
async def adm_item_detail(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    pid = int(callback.data.split(":")[1])
    prod = await db.get_product(pid)
    if not prod:
        await callback.answer("Ապրանքը չի գտնվել։")
        return
    # 0:id, 1:cat, 2:name, 3:desc, 4:price, 5:colors, 6:sizes, 7:photo, 8:in_stock
    _, _, name, desc, price, colors, sizes, _, in_stock = prod
    status_txt = "🟢 Առկա է" if in_stock else "🔴 Վերջացել է"
    text = (
        f"<b>{html.escape(name)}</b>\n"
        f"Կարգավիճակ՝ {status_txt}\n"
        f"Գույներ՝ {html.escape(colors)}\n"
        f"Չափսեր՝ {html.escape(sizes)}\n"
        f"Գին՝ <b>{price:,} ֏</b>\n"
        f"Նկարագրություն՝ {html.escape(desc)}"
    )
    try:
        await callback.message.edit_text(
            text,
            reply_markup=kb.admin_product_manage_kb(pid, in_stock),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        await callback.message.answer(
            text,
            reply_markup=kb.admin_product_manage_kb(pid, in_stock),
            parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_toggle:"))
async def adm_toggle_stock(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    pid = int(callback.data.split(":")[1])
    await db.toggle_product_stock(pid)
    await adm_item_detail(callback)


@router.callback_query(F.data.startswith("adm_del:"))
async def adm_delete_prod(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    pid = int(callback.data.split(":")[1])
    await db.delete_product(pid)
    await callback.message.edit_text("🗑 Ապրանքը ջնջվեց կատալոգից։")
    await callback.answer()


@router.callback_query(F.data.startswith("adm_price:"))
async def adm_edit_price_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    pid = int(callback.data.split(":")[1])
    await state.set_state(AdminEditPrice.new_price)
    await state.update_data(product_id=pid)
    await callback.message.answer(
        "💰 Գրեք նոր գինը միայն թվով (օրինակ՝ <code>16500</code>)․",
        reply_markup=kb.cancel_kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminEditPrice.new_price, F.text)
async def adm_edit_price_save(message: Message, state: FSMContext):
    clean_price = message.text.strip().replace(" ", "").replace(",", "")
    if not clean_price.isdigit():
        await message.answer("Գրեք միայն թիվ․")
        return
    data = await state.get_data()
    new_price = int(clean_price)
    await db.update_product_price(data["product_id"], new_price)
    await state.clear()
    await message.answer(
        f"✅ Գինը թարմացվեց՝ <b>{new_price:,} ֏</b>",
        reply_markup=kb.main_menu,
        parse_mode="HTML"
    )


@router.callback_query(F.data.in_({"adm_edit_delivery", "adm_edit_contact"}))
async def adm_edit_setting_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    key = "delivery_info" if callback.data == "adm_edit_delivery" else "contact_info"
    current_val = await db.get_setting(key)
    await state.set_state(AdminEditSetting.value)
    await state.update_data(key=key)
    await callback.message.answer(
        f"📝 <b>Ներկայիս տեքստը՝</b>\n\n{current_val}\n\n"
        f"━━━━━━━━━━━━━━\n"
        f"Ուղարկեք նոր տեքստը՝ այն փոխարինելու համար․",
        reply_markup=kb.cancel_kb,
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminEditSetting.value, F.text)
async def adm_edit_setting_save(message: Message, state: FSMContext):
    data = await state.get_data()
    await db.set_setting(data["key"], message.text)
    await state.clear()
    await message.answer("✅ Տեքստը հաջողությամբ թարմացվեց։", reply_markup=kb.main_menu)


@router.callback_query(F.data.startswith("ord_st:"))
async def adm_change_order_status(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        return
    _, oid_str, new_status = callback.data.split(":")
    oid = int(oid_str)
    order = await db.get_order(oid)
    if not order:
        await callback.answer("Պատվերը չի գտնվել։")
        return

    await db.update_order_status(oid, new_status)

    # Թարմացված order-ը կարդում ենք նորից
    order = await db.get_order(oid)

    client_messages = {
        "confirmed": f"✅ Ձեր <b>#{oid}</b> պատվերը հաստատվել է։ Շուտով կուղարկենք առաքման։",
        "shipped": f"🚚 Ձեր <b>#{oid}</b> պատվերը ուղարկված է։ Շնորհակալություն <b>Moriah</b>-ից օգտվելու համար ✝️",
        "cancelled": f"❌ Ձեր <b>#{oid}</b> պատվերը չեղարկվել է։ Հարցերի դեպքում կապվեք մեզ հետ։"
    }

    user_id = order[1]
    if new_status in client_messages:
        try:
            await bot.send_message(user_id, client_messages[new_status], parse_mode="HTML")
        except Exception:
            pass

    # Ամբողջությամբ վերակառուցում ենք հաղորդագրությունը DB-ից — այլևս string-split չկա
    new_text = build_admin_order_text(order)
    try:
        await callback.message.edit_text(
            new_text,
            reply_markup=kb.admin_order_kb(oid),  # կոճակները մնում են
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass

    await callback.answer("Կարգավիճակը թարմացվեց և հաճախորդը ծանուցվեց։")
