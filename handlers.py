import asyncio
from aiogram.exceptions import TelegramForbiddenError
async def safe_send(func, *args, **kwargs):
    try:
        return await func(*args, **kwargs)
    except TelegramForbiddenError:
        return None
    except Exception:
        return None


from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatMemberUpdated,
)

from filters import contains_bad_words
from database import (
    ensure_group,
    get_all_groups,
    set_group_limit,
    get_group_limit,
    set_required_channel,
    get_required_channel,
    ensure_user,
    add_invites,
    get_invited,
    top_inviters,
)

router = Router()


# =========================
# FSM states (PRIVATE panel)
# =========================
class PanelState(StatesGroup):
    choosing_group = State()
    waiting_add_group = State()
    waiting_custom_limit = State()
    waiting_channel = State()
    waiting_ads = State()


# =========================
# Helpers
# =========================
async def is_group_admin(bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


async def is_member_of_channel(bot, channel_id: int, user_id: int) -> bool:
    """
    Ishonchli ishlashi uchun botni kanalda ham admin qiling.
    """
    try:
        m = await bot.get_chat_member(channel_id, user_id)
        return m.status in ("member", "administrator", "creator")
    except Exception:
        return False


async def safe_edit(call: CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None):
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except Exception:
        try:
            await call.message.answer(text, reply_markup=markup)
        except Exception:
            pass


async def temp_warn(message: Message, text: str, seconds: int = 15, markup: InlineKeyboardMarkup | None = None):
    try:
        m = await message.answer(text, reply_markup=markup)
        await asyncio.sleep(seconds)
        await m.delete()
    except Exception:
        pass


# =========================
# Keyboards
# =========================
def kb_check_sub(channel_link: str | None) -> InlineKeyboardMarkup:
    rows = []
    if channel_link:
        rows.append([InlineKeyboardButton(text="📣 Kanalga o‘tish", url=channel_link)])
    rows.append([InlineKeyboardButton(text=" ", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_home() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Limit (odam qo‘shish)", callback_data="pl:open_limit")],
        [InlineKeyboardButton(text="📣 Kanal sharti (majburiy a'zo)", callback_data="pl:open_channel")],
        [InlineKeyboardButton(text="🚫 Kanal shartini o‘chirish", callback_data="pl:disable_channel")],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="pl:stats")],
        [InlineKeyboardButton(text="🖼 Reklama (rasm+matn) — bitta guruh", callback_data="pl:ads_one")],
        [InlineKeyboardButton(text="📣 Reklama — HAMMASIGA tarqatish", callback_data="pl:ads_all")],
        [InlineKeyboardButton(text="➕ Guruh qo‘shish (private uchun forward)", callback_data="pl:add_group")],
        [InlineKeyboardButton(text="🔁 Boshqa guruh tanlash", callback_data="pl:change_group")],
        [InlineKeyboardButton(text="❌ Yopish", callback_data="pl:close")],
    ])


def kb_limit() -> InlineKeyboardMarkup:
    vals = [0, 1, 2, 3, 5, 10]
    rows, row = [], []
    for v in vals:
        row.append(InlineKeyboardButton(text=str(v), callback_data=f"pl:limit:{v}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    rows.append([InlineKeyboardButton(text="✍️ Custom (son yozaman)", callback_data="pl:limit_custom")])
    rows.append([InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def kb_groups_for_admin(bot, user_id: int) -> InlineKeyboardMarkup:
    groups = await get_all_groups()
    rows = []

    for gid in groups[:350]:
        try:
            if not await is_group_admin(bot, gid, user_id):
                continue
            chat = await bot.get_chat(gid)
            title = getattr(chat, "title", None) or str(gid)
        except Exception:
            continue

        title = (title or str(gid)).strip()
        if len(title) > 40:
            title = title[:37] + "..."

        rows.append([InlineKeyboardButton(text=f"📌 {title}", callback_data=f"pl:pick:{gid}")])

    if not rows:
        rows.append([InlineKeyboardButton(text="➕ Guruh qo‘shish (forward)", callback_data="pl:add_group")])

    rows.append([InlineKeyboardButton(text="🔄 Yangilash", callback_data="pl:refresh_groups")])
    rows.append([InlineKeyboardButton(text="❌ Yopish", callback_data="pl:close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# =========================
# Bot guruhga qo‘shilganda DBga yozib qo‘yish
# =========================
@router.my_chat_member()
async def on_bot_membership_update(event: ChatMemberUpdated):
    try:
        if event.chat.type in ("group", "supergroup"):
            await ensure_group(event.chat.id)
    except Exception:
        pass


# =========================
# PRIVATE PANEL: /start
# =========================
@router.message(CommandStart(), F.chat.type == ChatType.PRIVATE)
async def private_start(msg: Message, state: FSMContext):
    await state.clear()
    await state.update_data(ads_target="one")  # default
    await state.set_state(PanelState.choosing_group)

    kb = await kb_groups_for_admin(msg.bot, msg.from_user.id)
    await msg.answer(
        "🛠 <b>Admin panel (PRIVATE)</b>\n\n"
        "Qaysi guruhni boshqaramiz?\n\n"
        "⚠️ Private guruhlar @username bilan topilmaydi.\n"
        "Agar guruh chiqmasa: ➕ Guruh qo‘shish (forward).",
        reply_markup=kb
    )


@router.callback_query(F.data == "pl:refresh_groups")
async def refresh_groups(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await state.set_state(PanelState.choosing_group)
    kb = await kb_groups_for_admin(call.bot, call.from_user.id)
    await safe_edit(call, "🔄 Yangilandi. Guruh tanlang:", kb)


@router.callback_query(F.data.startswith("pl:pick:"))
async def pick_group(call: CallbackQuery, state: FSMContext):
    await call.answer()
    gid = int(call.data.split("pl:pick:", 1)[1])

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Siz bu guruh admini emassiz", show_alert=True)
        return

    await state.update_data(selected_gid=gid)
    await state.update_data(ads_target="one")
    await state.set_state(None)

    try:
        chat = await call.bot.get_chat(gid)
        title = getattr(chat, "title", None) or str(gid)
    except Exception:
        title = str(gid)

    limit = await get_group_limit(gid)
    ch_id, ch_link = await get_required_channel(gid)

    await safe_edit(
        call,
        "✅ <b>Guruh tanlandi</b>\n"
        f"🏷 <b>{title}</b>\n"
        f"🆔 <code>{gid}</code>\n\n"
        f"👥 Limit: <b>{limit}</b>\n"
        f"📣 Kanal sharti: <b>{'ON' if ch_id else 'OFF'}</b>\n"
        + (f"🔗 Kanal: {ch_link}\n" if ch_link else ""),
        kb_home()
    )


@router.callback_query(F.data == "pl:home")
async def panel_home(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await state.set_state(PanelState.choosing_group)
        kb = await kb_groups_for_admin(call.bot, call.from_user.id)
        await safe_edit(call, "Guruh tanlang:", kb)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Siz bu guruhda admin emassiz", show_alert=True)
        await state.clear()
        kb = await kb_groups_for_admin(call.bot, call.from_user.id)
        await safe_edit(call, "Guruh tanlang:", kb)
        return

    limit = await get_group_limit(gid)
    ch_id, ch_link = await get_required_channel(gid)

    await safe_edit(
        call,
        "🛠 <b>Admin panel</b>\n"
        f"🆔 <code>{gid}</code>\n"
        f"👥 Limit: <b>{limit}</b>\n"
        f"📣 Kanal sharti: <b>{'ON' if ch_id else 'OFF'}</b>\n"
        + (f"🔗 Kanal: {ch_link}\n" if ch_link else ""),
        kb_home()
    )


@router.callback_query(F.data == "pl:change_group")
async def change_group(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await state.set_state(PanelState.choosing_group)
    kb = await kb_groups_for_admin(call.bot, call.from_user.id)
    await safe_edit(call, "👥 Boshqa guruh tanlang:", kb)


@router.callback_query(F.data == "pl:close")
async def close_panel(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await state.clear()
    await safe_edit(call, "✅ Yopildi. Qayta ochish: /start", None)


# =========================
# MANUAL ADD GROUP (PRIVATE group uchun: FORWARD)
# =========================
@router.callback_query(F.data == "pl:add_group")
async def add_group_prompt(call: CallbackQuery, state: FSMContext):
    await call.answer()
    await state.set_state(PanelState.waiting_add_group)
    await safe_edit(
        call,
        "➕ <b>Guruh qo‘shish (PRIVATE uchun)</b>\n\n"
        "✅ Guruhdan istalgan xabarni botga FORWARD qiling.\n\n"
        "⚠️ Shartlar:\n"
        "- Bot guruhda bo‘lsin\n"
        "- Bot guruhda admin bo‘lsin\n"
        "- Siz o‘sha guruhda admin bo‘ling",
        InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]
        ])
    )


@router.message(PanelState.waiting_add_group, F.chat.type == ChatType.PRIVATE)
async def add_group_save(msg: Message, state: FSMContext):
    gid = None
    if msg.forward_from_chat and msg.forward_from_chat.type in ("group", "supergroup"):
        gid = msg.forward_from_chat.id

    if not gid:
        await msg.answer("❌ Private guruhni topish uchun guruhdan xabarni FORWARD qiling.")
        return

    if not await is_group_admin(msg.bot, gid, msg.from_user.id):
        await msg.answer("❌ Siz admin emassiz yoki bot guruhda yo‘q/admin emas.")
        return

    await ensure_group(gid)
    await state.update_data(selected_gid=gid)
    await state.set_state(None)
    await msg.answer("✅ Guruh qo‘shildi! Panel: /start")


# =========================
# LIMIT (PRIVATE)
# =========================
@router.callback_query(F.data == "pl:open_limit")
async def open_limit(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    current = await get_group_limit(gid)
    await safe_edit(
        call,
        "👥 <b>Limit sozlash</b>\n"
        "0 — cheklov o‘chadi.\n\n"
        f"📌 Hozirgi limit: <b>{current}</b>\n"
        "Tanlang:",
        kb_limit()
    )


@router.callback_query(F.data.startswith("pl:limit:"))
async def set_limit_fast(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    limit = int(call.data.split("pl:limit:", 1)[1])
    if limit < 0 or limit > 50:
        await call.answer("Limit 0..50", show_alert=True)
        return

    await set_group_limit(gid, limit)
    await safe_edit(
        call,
        f"✅ Limit <b>{limit}</b> o‘rnatildi.",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


@router.callback_query(F.data == "pl:limit_custom")
async def limit_custom(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    await state.set_state(PanelState.waiting_custom_limit)
    await safe_edit(
        call,
        "✍️ <b>Custom limit</b>\n"
        "0..50 oralig‘ida SON yuboring.\n"
        "0 — cheklov o‘chadi.",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


@router.message(PanelState.waiting_custom_limit, F.chat.type == ChatType.PRIVATE, F.text.regexp(r"^\d+$"))
async def save_custom_limit(msg: Message, state: FSMContext):
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await msg.answer("Avval guruh tanlang: /start")
        await state.clear()
        return

    if not await is_group_admin(msg.bot, gid, msg.from_user.id):
        await msg.answer("❌ Siz admin emassiz.")
        await state.clear()
        return

    limit = int(msg.text)
    if limit < 0 or limit > 50:
        await msg.answer("❌ Limit 0..50 orasida bo‘lsin.")
        return

    await set_group_limit(gid, limit)
    await state.set_state(None)
    await msg.answer(f"✅ Limit {limit} o‘rnatildi. Panel: /start")


# =========================
# CHANNEL requirement (PRIVATE)
# =========================
@router.callback_query(F.data == "pl:open_channel")
async def open_channel(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    await state.set_state(PanelState.waiting_channel)
    await safe_edit(
        call,
        "📣 <b>Kanal sharti</b>\n\n"
        "Kanalni yuboring:\n"
        "✅ @kanalusername\n"
        "yoki\n"
        "✅ kanaldan postni FORWARD qiling.\n\n"
        "⚠️ Tekshiruv ishonchli bo‘lishi uchun bot kanalda ham admin bo‘lsin.",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


@router.message(PanelState.waiting_channel, F.chat.type == ChatType.PRIVATE)
async def save_channel(msg: Message, state: FSMContext):
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await msg.answer("Avval guruh tanlang: /start")
        await state.clear()
        return

    if not await is_group_admin(msg.bot, gid, msg.from_user.id):
        await msg.answer("❌ Siz admin emassiz.")
        await state.clear()
        return

    channel_id = None
    channel_link = None

    if msg.forward_from_chat and msg.forward_from_chat.type == "channel":
        channel_id = msg.forward_from_chat.id
        if msg.forward_from_chat.username:
            channel_link = f"https://t.me/{msg.forward_from_chat.username}"
    else:
        t = (msg.text or "").strip()
        if t.startswith("@") and len(t) > 2:
            try:
                chat = await msg.bot.get_chat(t)
                if chat.type == "channel":
                    channel_id = chat.id
                    if chat.username:
                        channel_link = f"https://t.me/{chat.username}"
            except Exception:
                channel_id = None

    if not channel_id:
        await msg.answer("❌ Kanalni aniqlay olmadim. @username yuboring yoki forward qiling.")
        return

    await set_required_channel(gid, int(channel_id), channel_link)
    await state.set_state(None)
    await msg.answer("✅ Kanal sharti yoqildi. Panel: /start")


@router.callback_query(F.data == "pl:disable_channel")
async def disable_channel(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    await set_required_channel(gid, None, None)
    await safe_edit(
        call,
        "✅ Kanal sharti o‘chirildi.",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


# =========================
# STATS (PRIVATE)
# =========================
@router.callback_query(F.data == "pl:stats")
async def stats(call: CallbackQuery, state: FSMContext):
    await call.answer()
    data = await state.get_data()
    gid = data.get("selected_gid")

    if not gid:
        await safe_edit(call, "Avval guruh tanlang: /start", None)
        return

    if not await is_group_admin(call.bot, gid, call.from_user.id):
        await call.answer("❌ Admin emassiz", show_alert=True)
        return

    limit = await get_group_limit(gid)
    ch_id, ch_link = await get_required_channel(gid)
    top = await top_inviters(gid, limit=10)

    text = (
        "📊 <b>Statistika</b>\n"
        f"🆔 <code>{gid}</code>\n"
        f"👥 Limit: <b>{limit}</b>\n"
        f"📣 Kanal sharti: <b>{'ON' if ch_id else 'OFF'}</b>\n"
        + (f"🔗 Kanal: {ch_link}\n" if ch_link else "")
        + "\n🏆 <b>Top inviters</b>\n"
    )

    if not top:
        text += "— Invite yo‘q\n"
    else:
        for i, (uid, inv) in enumerate(top, start=1):
            text += f"{i}) <a href='tg://user?id={uid}'>user</a> — <b>{inv}</b>\n"

    await safe_edit(
        call,
        text,
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


# =========================
# ADS (PRIVATE): bitta guruh / hammasi
# =========================
async def _ads_prompt(call: CallbackQuery, state: FSMContext, target: str):
    await call.answer()
    data = await state.get_data()
    selected_gid = data.get("selected_gid")

    if not selected_gid:
        await safe_edit(call, "Avval /start qilib guruh tanlang.", None)
        return

    if not await is_group_admin(call.bot, selected_gid, call.from_user.id):
        await call.answer("❌ Siz admin emassiz", show_alert=True)
        return

    await state.update_data(ads_target=target)
    await state.set_state(PanelState.waiting_ads)

    title = "BITTA GURUHGA" if target == "one" else "HAMMASIGA TARQATISH"
    await safe_edit(
        call,
        f"🖼 <b>Reklama — {title}</b>\n\n"
        "✅ Botga rasm yuboring va pastiga caption (matn) yozing.\n"
        "Yoki faqat matn yuborsangiz ham bo‘ladi.",
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Panel", callback_data="pl:home")]])
    )


@router.callback_query(F.data == "pl:ads_one")
async def ads_one_start(call: CallbackQuery, state: FSMContext):
    await _ads_prompt(call, state, target="one")


@router.callback_query(F.data == "pl:ads_all")
async def ads_all_start(call: CallbackQuery, state: FSMContext):
    await _ads_prompt(call, state, target="all")


@router.message(PanelState.waiting_ads, F.chat.type == ChatType.PRIVATE, F.photo)
async def ads_send_photo(msg: Message, state: FSMContext):
    data = await state.get_data()
    target = data.get("ads_target", "one")
    selected_gid = data.get("selected_gid")

    if not selected_gid:
        await msg.answer("Avval guruh tanlang: /start")
        await state.clear()
        return

    caption = msg.html_text if msg.html_text else (msg.caption or "")
    photo_id = msg.photo[-1].file_id

    if target != "all":
        try:
            await msg.bot.send_photo(selected_gid, photo=photo_id, caption=caption)
            await msg.answer("✅ Rasm+matn reklama yuborildi. Panel: /start")
        except Exception:
            await msg.answer("❌ Yuborib bo‘lmadi. (Bot guruhda adminmi?)")

        await state.update_data(ads_target="one")
        await state.set_state(None)
        return

    groups = await get_all_groups()
    ok_count, fail_count = 0, 0

    for gid in groups:
        try:
            await msg.bot.send_photo(gid, photo=photo_id, caption=caption)
            ok_count += 1
        except Exception:
            fail_count += 1
        await asyncio.sleep(0.4)

    await msg.answer(f"✅ Tarqatish tugadi.\n\nYuborildi: {ok_count}\nXato: {fail_count}")

    await state.update_data(ads_target="one")
    await state.set_state(None)


@router.message(PanelState.waiting_ads, F.chat.type == ChatType.PRIVATE)
async def ads_send_text(msg: Message, state: FSMContext):
    data = await state.get_data()
    target = data.get("ads_target", "one")
    selected_gid = data.get("selected_gid")

    if not selected_gid:
        await msg.answer("Avval guruh tanlang: /start")
        await state.clear()
        return

    text = msg.html_text if msg.html_text else (msg.text or "")
    if not text.strip():
        await msg.answer("❌ Matn bo‘sh.")
        return

    if target != "all":
        try:
            await msg.bot.send_message(selected_gid, text)
            await msg.answer("✅ Matnli reklama yuborildi. Panel: /start")
        except Exception:
            await msg.answer("❌ Yuborib bo‘lmadi. (Bot guruhda adminmi?)")

        await state.update_data(ads_target="one")
        await state.set_state(None)
        return

    groups = await get_all_groups()
    ok_count, fail_count = 0, 0

    for gid in groups:
        try:
            await msg.bot.send_message(gid, text)
            ok_count += 1
        except Exception:
            fail_count += 1
        await asyncio.sleep(0.4)

    await msg.answer(f"✅ Tarqatish tugadi.\n\nYuborildi: {ok_count}\nXato: {fail_count}")

    await state.update_data(ads_target="one")
    await state.set_state(None)


# =========================
# GROUP: join/left cleanup + invite count
# =========================
@router.message(F.new_chat_members)
async def on_new_members(msg: Message):
    await ensure_group(msg.chat.id)

    inviter_id = msg.from_user.id
    added_count = 0

    for m in msg.new_chat_members:
        if m.is_bot:
            continue
        if inviter_id != m.id:
            added_count += 1

    if added_count > 0:
        await ensure_user(inviter_id, msg.chat.id)
        await add_invites(inviter_id, msg.chat.id, added_count)

    try:
        await msg.delete()
    except Exception:
        pass


@router.message(F.left_chat_member)
async def on_left_member(msg: Message):
    await ensure_group(msg.chat.id)
    try:
        await msg.delete()
    except Exception:
        pass


# =========================
# GROUP: enforcement helpers
# =========================
async def enforce_rules(msg: Message):
    # Kanal sharti
    required_channel_id, required_channel_link = await get_required_channel(msg.chat.id)
    need_channel = False
    if required_channel_id:
        ok = await is_member_of_channel(msg.bot, int(required_channel_id), msg.from_user.id)
        need_channel = not ok

    # Invite limit
    limit = await get_group_limit(msg.chat.id)
    need_invites = False
    left_to_add = 0
    if limit and int(limit) > 0:
        invited = await get_invited(msg.from_user.id, msg.chat.id)
        if invited < int(limit):
            need_invites = True
            left_to_add = int(limit) - invited

    if need_channel or need_invites:
        try:
            await msg.delete()
        except Exception:
            pass

        parts = []
        if need_channel:
            parts.append("📣 Kanalga a’zo bo‘ling.")
        if need_invites:
            parts.append(f"👥 Yozish uchun yana <b>{left_to_add}</b> ta odam qo‘shing.")

        warn = (
            f"🚫 <a href='tg://user?id={msg.from_user.id}'>{msg.from_user.full_name}</a>\n\n"
            + "\n".join(parts)
        )
        markup = kb_check_sub(required_channel_link) if need_channel else None
        await temp_warn(msg, warn, seconds=15, markup=markup)


# =========================
# GROUP: TEXT (18+ + rules)
# =========================
@router.message(F.text & (F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP})))
async def group_text_handler(msg: Message):
    await ensure_group(msg.chat.id)
    await ensure_user(msg.from_user.id, msg.chat.id)

    # Adminlar cheklanmasin
    try:
        member = await msg.bot.get_chat_member(msg.chat.id, msg.from_user.id)
        if member.status in ("administrator", "creator"):
            return
    except Exception:
        return

    text = msg.text or ""

    if contains_bad_words(text):
        try:
            await msg.delete()
        except Exception:
            pass

        await temp_warn(
            msg,
            f"⚠️ <a href='tg://user?id={msg.from_user.id}'>{msg.from_user.full_name}</a>, 18+ so‘z taqiqlangan!",
            seconds=10
        )
        return

    await enforce_rules(msg)


# =========================
# GROUP: CAPTION (18+ + rules)
# =========================
@router.message(F.caption & (F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP})))
async def group_caption_handler(msg: Message):
    await ensure_group(msg.chat.id)
    await ensure_user(msg.from_user.id, msg.chat.id)

    try:
        member = await msg.bot.get_chat_member(msg.chat.id, msg.from_user.id)
        if member.status in ("administrator", "creator"):
            return
    except Exception:
        return

    caption = msg.caption or ""

    if contains_bad_words(caption):
        try:
            await msg.delete()
        except Exception:
            pass

        await temp_warn(
            msg,
            f"⚠️ <a href='tg://user?id={msg.from_user.id}'>{msg.from_user.full_name}</a>, 18+ so‘z taqiqlangan!",
            seconds=10
        )
        return

    await enforce_rules(msg)


# =========================
# GROUP: "A'zo bo'ldim (tekshir)" tugmasi
# =========================
@router.callback_query(F.data == "check_sub")
async def check_sub(call: CallbackQuery):
    await call.answer()

    if call.message.chat.type not in ("group", "supergroup"):
        return

    required_channel_id, _link = await get_required_channel(call.message.chat.id)
    if not required_channel_id:
        await call.answer("Bu guruhda kanal sharti yo‘q.", show_alert=True)
        return

    ok = await is_member_of_channel(call.bot, int(required_channel_id), call.from_user.id)
    if ok:
        await call.answer("✅ A’zo ekansiz. Endi yozishingiz mumkin.", show_alert=True)
    else:
        await call.answer("❌ Hali a’zo emassiz. Kanalga a’zo bo‘ling.", show_alert=True)
