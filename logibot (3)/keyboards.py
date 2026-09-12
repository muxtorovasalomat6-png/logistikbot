from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from config import MAX_ACCOUNT_SLOTS

def main_menu() -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton(text="🤖 Bot: Kanal qo'shish"), KeyboardButton(text="🤖 Bot: Kanal chiqarish")],
        [KeyboardButton(text="🔑 Akkaunt ulash"), KeyboardButton(text="📡 Akkauntlarim")],
        [KeyboardButton(text="👤 Guruh qo'shish"), KeyboardButton(text="👤 Guruh chiqarish")],
        [KeyboardButton(text="📋 Hammasi ro'yxati")],
        [KeyboardButton(text="📝 Xabar qo'shish"), KeyboardButton(text="📨 Xabarlarim")],
        [KeyboardButton(text="🗓 Rejalarim")],
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


def account_slots_kb(accounts: list, action_prefix: str) -> InlineKeyboardMarkup:
    """MAX_ACCOUNT_SLOTS ta slot tugmasi. Ulangan bo'lsa nomi, bo'lmasa 'Bo'sh' ko'rsatiladi."""
    by_slot = {a["slot"]: a for a in accounts}
    rows = []
    for slot in range(1, MAX_ACCOUNT_SLOTS + 1):
        acc = by_slot.get(slot)
        label = f"{slot}-akkaunt: {acc['display_name']}" if acc else f"{slot}-akkaunt: bo'sh"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"{action_prefix}:{slot}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def login_method_kb(slot: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="📱 Telefon + SMS kod orqali", callback_data=f"loginphone:{slot}")],
        [InlineKeyboardButton(text="🔐 Tayyor Session string orqali", callback_data=f"loginsession:{slot}")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def account_remove_kb(accounts: list) -> InlineKeyboardMarkup:
    rows = []
    for acc in accounts:
        rows.append([InlineKeyboardButton(
            text=f"❌ {acc['slot']}-akkaunt: {acc['display_name']}",
            callback_data=f"rmacc:{acc['slot']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def groups_multiselect_kb(groups: list, selected_ids: set, slot: int, page: int = 0, per_page: int = 8) -> InlineKeyboardMarkup:
    start = page * per_page
    chunk = groups[start:start + per_page]
    rows = []
    for g in chunk:
        mark = "✅" if g["chat_id"] in selected_ids else "☐"
        title = g["title"][:35]
        rows.append([InlineKeyboardButton(text=f"{mark} {title}", callback_data=f"tgl:{slot}:{g['chat_id']}:{page}")])

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"gpage:{slot}:{page-1}"))
    if start + per_page < len(groups):
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"gpage:{slot}:{page+1}"))
    if nav:
        rows.append(nav)

    rows.append([InlineKeyboardButton(text="✅ Tayyor / Saqlash", callback_data=f"gdone:{slot}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ub_channels_remove_kb(channels: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in channels:
        title = ch["title"] or str(ch["chat_id"])
        rows.append([InlineKeyboardButton(
            text=f"❌ [{ch['slot']}] {title}",
            callback_data=f"delubch:{ch['id']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
    )


def channels_remove_kb(channels: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in channels:
        title = ch["title"] or str(ch["chat_id"])
        rows.append([InlineKeyboardButton(text=f"❌ {title}", callback_data=f"delch:{ch['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def messages_list_kb(messages: list) -> InlineKeyboardMarkup:
    rows = []
    for m in messages:
        preview = m["content"][:30].replace("\n", " ")
        rows.append([InlineKeyboardButton(text=f"📨 {preview}...", callback_data=f"msg:{m['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def message_actions_kb(message_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="🚀 Hozir yuborish", callback_data=f"sendnow:{message_id}")],
        [InlineKeyboardButton(text="⏰ Belgilangan vaqtda (bir marta)", callback_data=f"schedonce:{message_id}")],
        [InlineKeyboardButton(text="🔁 Har X daqiqada (takrorlanuvchi)", callback_data=f"schedint:{message_id}")],
        [InlineKeyboardButton(text="🗑 Xabarni o'chirish", callback_data=f"delmsg:{message_id}")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def target_pick_kb(action: str, message_id: int, has_bot_channels: bool, accounts: list) -> InlineKeyboardMarkup:
    """Qaysi manba orqali yuborish: Bot (kanallar) yoki qaysi userbot akkaunt (guruhlar)."""
    rows = []
    if has_bot_channels:
        rows.append([InlineKeyboardButton(
            text="🤖 Bot orqali (kanallar)",
            callback_data=f"tgt{action}:{message_id}:bot:0",
        )])
    for acc in accounts:
        rows.append([InlineKeyboardButton(
            text=f"👤 {acc['slot']}-akkaunt: {acc['display_name']} (guruhlar)",
            callback_data=f"tgt{action}:{message_id}:ub:{acc['slot']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def scheduled_jobs_kb(jobs: list) -> InlineKeyboardMarkup:
    rows = []
    for j in jobs:
        preview = (j["message_content"] or "")[:20].replace("\n", " ")
        method = j.get("method", "bot")
        slot = j.get("account_slot", 1)
        src = "🤖Bot" if method == "bot" else f"👤{slot}-akk"
        if j["job_type"] == "once":
            label = f"⏰ [{src}] {j['run_at']} — {preview}"
        else:
            label = f"🔁 [{src}] har {j['interval_minutes']} daq — {preview}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"deljob:{j['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
