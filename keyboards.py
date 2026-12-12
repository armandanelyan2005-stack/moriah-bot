from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="👕 Մայկաներ"), KeyboardButton(text="🧥 Հուդիներ")],
        [KeyboardButton(text="🛒 Զամբյուղ"), KeyboardButton(text="📦 Իմ պատվերները")],
        [KeyboardButton(text="🚚 Առաքում և վճարում"), KeyboardButton(text="✝️ Մեր մասին / Կապ")]
    ],
    resize_keyboard=True
)

cancel_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Չեղարկել")]],
    resize_keyboard=True
)

phone_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📱 Ուղարկել հեռախոսահամարը", request_contact=True)],
        [KeyboardButton(text="❌ Չեղարկել")]
    ],
    resize_keyboard=True
)


def product_card_kb(
    product_id: int,
    colors: list[str],
    selected_color_idx: int,
    sizes: list[str],
    index: int,
    total: int,
    category: str
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    color_buttons = []
    for c_idx, col in enumerate(colors):
        mark = "☑️ " if c_idx == selected_color_idx else "🎨 "
        color_buttons.append(
            InlineKeyboardButton(
                text=f"{mark}{col}",
                callback_data=f"pickcol:{category}:{index}:{c_idx}"
            )
        )
    if color_buttons:
        color_builder = InlineKeyboardBuilder()
        color_builder.add(*color_buttons)
        color_builder.adjust(2)
        builder.attach(color_builder)

    size_buttons = []
    for s_idx, sz in enumerate(sizes):
        size_buttons.append(
            InlineKeyboardButton(
                text=f"🛒 {sz}",
                callback_data=f"addcart:{product_id}:{selected_color_idx}:{s_idx}"
            )
        )
    if size_buttons:
        size_builder = InlineKeyboardBuilder()
        size_builder.add(*size_buttons)
        size_builder.adjust(4)
        builder.attach(size_builder)

    if total > 1:
        prev_idx = (index - 1) % total
        next_idx = (index + 1) % total
        builder.row(
            InlineKeyboardButton(text="⬅️", callback_data=f"nav:{category}:{prev_idx}"),
            InlineKeyboardButton(text=f"{index + 1}/{total}", callback_data="noop"),
            InlineKeyboardButton(text="➡️", callback_data=f"nav:{category}:{next_idx}")
        )

    return builder.as_markup()


def cart_kb(items: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for idx, (cart_id, name, _, color, size, qty) in enumerate(items, 1):
        builder.row(
            InlineKeyboardButton(text="➖", callback_data=f"qtycart:{cart_id}:dec"),
            InlineKeyboardButton(text=f"#{idx} ({size}) ×{qty}", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"qtycart:{cart_id}:inc"),
            InlineKeyboardButton(text="❌", callback_data=f"delcart:{cart_id}")
        )
    builder.row(InlineKeyboardButton(text="✅ Ձևակերպել պատվերը", callback_data="checkout"))
    builder.row(InlineKeyboardButton(text="🗑 Դատարկել ամբողջ զամբյուղը", callback_data="clear_cart"))
    return builder.as_markup()


admin_menu_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="➕ Ավելացնել ապրանք", callback_data="adm_add_prod")],
    [InlineKeyboardButton(text="📋 Ապրանքների ցանկ / Կառավարում", callback_data="adm_list_prod")],
    [InlineKeyboardButton(text="📊 Վիճակագրություն", callback_data="adm_stats")],
    [InlineKeyboardButton(text="🚚 Փոխել «Առաքում և վճարում» տեքստը", callback_data="adm_edit_delivery")],
    [InlineKeyboardButton(text="✝️ Փոխել «Մեր մասին / Կապ» տեքստը", callback_data="adm_edit_contact")]
])


def admin_category_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👕 Մայկա (T-shirt)", callback_data="adm_cat:tshirt"),
            InlineKeyboardButton(text="🧥 Հուդի (Hoodie)", callback_data="adm_cat:hoodie")
        ]
    ])


def admin_product_manage_kb(product_id: int, in_stock: int) -> InlineKeyboardMarkup:
    stock_text = "🔴 Նշել՝ Վերջացել է" if in_stock else "🟢 Նշել՝ Առկա է"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=stock_text, callback_data=f"adm_toggle:{product_id}")],
        [InlineKeyboardButton(text="💰 Փոխել գինը", callback_data=f"adm_price:{product_id}")],
        [InlineKeyboardButton(text="🗑 Ջնջել ապրանքը", callback_data=f"adm_del:{product_id}")],
        [InlineKeyboardButton(text="🔙 Հետ", callback_data="adm_list_prod")]
    ])


def admin_order_kb(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Հաստատել", callback_data=f"ord_st:{order_id}:confirmed"),
            InlineKeyboardButton(text="🚚 Ուղարկված է", callback_data=f"ord_st:{order_id}:shipped")
        ],
        [InlineKeyboardButton(text="❌ Չեղարկել պատվերը", callback_data=f"ord_st:{order_id}:cancelled")]
    ])
