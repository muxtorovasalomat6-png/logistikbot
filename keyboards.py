from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)

def main_menu() -> ReplyKeyboardMarkup:
    kb = [
        [KeyboardButton(text="➕ Kanal qo'shish"), KeyboardButton(text="➖ Kanal chiqarish")],
        [KeyboardButton(text="📋 Kanallarim")],
        [KeyboardButton(text="📝 Xabar qo'shish"), KeyboardButton(text="📨 Xabarlarim")],
        [KeyboardButton(text="🗓 Rejalarim")],
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)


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
        [InlineKeyboardButton(text="🚀 Hozir barchaga yuborish", callback_data=f"sendnow:{message_id}")],
        [InlineKeyboardButton(text="⏰ Belgilangan vaqtda (bir marta)", callback_data=f"schedonce:{message_id}")],
        [InlineKeyboardButton(text="🔁 Har X daqiqada (takrorlanuvchi)", callback_data=f"schedint:{message_id}")],
        [InlineKeyboardButton(text="🗑 Xabarni o'chirish", callback_data=f"delmsg:{message_id}")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def scheduled_jobs_kb(jobs: list) -> InlineKeyboardMarkup:
    rows = []
    for j in jobs:
        preview = (j["message_content"] or "")[:20].replace("\n", " ")
        if j["job_type"] == "once":
            label = f"⏰ {j['run_at']} — {preview}"
        else:
            label = f"🔁 har {j['interval_minutes']} daq — {preview}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"deljob:{j['id']}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
