from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def admin_panel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Limit sozlash", callback_data="set_limit")],
        [InlineKeyboardButton(text="📣 Kanalni majburiy qilish", callback_data="set_channel")],
        [InlineKeyboardButton(text="🚫 Kanal shartini o‘chirish", callback_data="disable_channel")],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="stats")],
        [InlineKeyboardButton(text="📢 E'lon/Ads", callback_data="send_ads")],
    ])

def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="cancel")]
    ])

def check_sub_kb(channel_link: str | None) -> InlineKeyboardMarkup:
    rows = []
    if channel_link:
        rows.append([InlineKeyboardButton(text="📣 Kanalga o‘tish", url=channel_link)])
    rows.append([InlineKeyboardButton(text="✅ A'zo bo'ldim (tekshir)", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
