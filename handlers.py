import logging
from datetime import datetime

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

import database as db
import keyboards as kb
import scheduler as sch
from states import AddChannel, AddMessage, ScheduleOnce, ScheduleInterval
from config import is_allowed

logger = logging.getLogger(__name__)
router = Router()


def _check_access(user_id: int) -> bool:
    return is_allowed(user_id)


# ---------------- START ----------------

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    if not _check_access(message.from_user.id):
        await message.answer("Kechirasiz, sizda bu botdan foydalanish huquqi yo'q.")
        return
    await message.answer(
        "Assalomu alaykum! 👋\n\n"
        "Men orqali xabarlaringizni barcha qo'shgan kanallaringizga bir necha soniyada, "
        "yoki siz belgilagan vaqtda avtomatik yubora olasiz.\n\n"
        "Boshlash uchun avval meni kanalingizga <b>admin</b> qilib qo'shing, "
        "so'ng '➕ Kanal qo'shish' tugmasini bosing.",
        reply_markup=kb.main_menu(),
    )


@router.message(F.text == "❌ Bekor qilish")
async def cancel_any(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=kb.main_menu())


# ---------------- ADD CHANNEL ----------------

@router.message(F.text == "➕ Kanal qo'shish")
async def add_channel_start(message: Message, state: FSMContext):
    if not _check_access(message.from_user.id):
        return
    await state.set_state(AddChannel.waiting_forward)
    await message.answer(
        "1️⃣ Meni kanalingizga <b>admin</b> qilib qo'shing (xabar yuborish huquqi bilan).\n"
        "2️⃣ Shu kanaldan istalgan bir xabarni menga forward qiling "
        "(yoki kanal username'ini @ bilan yuboring, masalan @mening_kanalim).",
        reply_markup=kb.cancel_kb(),
    )


@router.message(AddChannel.waiting_forward)
async def add_channel_receive(message: Message, state: FSMContext, bot: Bot):
    if not _check_access(message.from_user.id):
        return

    chat_id = None
    title = None

    if message.forward_from_chat is not None:
        chat_id = message.forward_from_chat.id
        title = message.forward_from_chat.title
    elif message.text and message.text.startswith("@"):
        username = message.text.strip()
        try:
            chat = await bot.get_chat(username)
            chat_id = chat.id
            title = chat.title
        except Exception as e:
            await message.answer(f"Kanal topilmadi yoki botga ruxsat yo'q: {e}")
            return
    else:
        await message.answer(
            "Iltimos, kanaldan xabarni forward qiling yoki @username yuboring."
        )
        return

    # Botning shu kanalda admin ekanini va yozish huquqi borligini tekshiramiz
    try:
        member = await bot.get_chat_member(chat_id, bot.id)
        if member.status not in ("administrator", "creator"):
            await message.answer(
                "❗️ Men hali bu kanalda admin emasman. "
                "Iltimos, meni kanalga admin qilib qo'shing va qaytadan urinib ko'ring."
            )
            return
    except Exception as e:
        await message.answer(
            f"Kanalni tekshirib bo'lmadi. Men kanalga admin sifatida qo'shilganimga ishonch hosil qiling.\nXato: {e}"
        )
        return

    await db.add_channel(message.from_user.id, chat_id, title or str(chat_id))
    await state.clear()
    await message.answer(
        f"✅ Kanal qo'shildi: <b>{title or chat_id}</b>",
        reply_markup=kb.main_menu(),
    )


# ---------------- REMOVE CHANNEL ----------------

@router.message(F.text == "➖ Kanal chiqarish")
async def remove_channel_list(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_channels(message.from_user.id)
    if not channels:
        await message.answer("Sizda hali qo'shilgan kanal yo'q.")
        return
    await message.answer("O'chirmoqchi bo'lgan kanalni tanlang:", reply_markup=kb.channels_remove_kb(channels))


@router.callback_query(F.data.startswith("delch:"))
async def remove_channel_cb(callback: CallbackQuery):
    channel_row_id = int(callback.data.split(":")[1])
    await db.remove_channel(callback.from_user.id, channel_row_id)
    await callback.message.edit_text("✅ Kanal ro'yxatdan o'chirildi.")
    await callback.answer()


# ---------------- LIST CHANNELS ----------------

@router.message(F.text == "📋 Kanallarim")
async def list_channels(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_channels(message.from_user.id)
    if not channels:
        await message.answer("Sizda hali qo'shilgan kanal yo'q.")
        return
    text = "📋 <b>Sizning kanallaringiz</b>:\n\n"
    for i, ch in enumerate(channels, 1):
        text += f"{i}. {ch['title'] or ch['chat_id']}\n"
    text += f"\nJami: {len(channels)} ta"
    await message.answer(text)


# ---------------- ADD MESSAGE ----------------

@router.message(F.text == "📝 Xabar qo'shish")
async def add_message_start(message: Message, state: FSMContext):
    if not _check_access(message.from_user.id):
        return
    await state.set_state(AddMessage.waiting_text)
    await message.answer("Yubormoqchi bo'lgan xabar matnini kiriting:", reply_markup=kb.cancel_kb())


@router.message(AddMessage.waiting_text)
async def add_message_receive(message: Message, state: FSMContext):
    if not _check_access(message.from_user.id):
        return
    if not message.text:
        await message.answer("Iltimos, matn shaklida xabar yuboring.")
        return
    msg_id = await db.add_message(message.from_user.id, message.text)
    await state.clear()
    await message.answer(
        "✅ Xabar saqlandi. Uni '📨 Xabarlarim' bo'limidan tanlab, "
        "hozir yoki belgilangan vaqtda yuborishingiz mumkin.",
        reply_markup=kb.main_menu(),
    )


# ---------------- LIST MESSAGES ----------------

@router.message(F.text == "📨 Xabarlarim")
async def list_messages(message: Message):
    if not _check_access(message.from_user.id):
        return
    messages = await db.get_messages(message.from_user.id)
    if not messages:
        await message.answer("Sizda hali saqlangan xabar yo'q.")
        return
    await message.answer("Xabarni tanlang:", reply_markup=kb.messages_list_kb(messages))


@router.callback_query(F.data.startswith("msg:"))
async def message_actions(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    msg = await db.get_message(callback.from_user.id, message_id)
    if not msg:
        await callback.answer("Topilmadi", show_alert=True)
        return
    await callback.message.answer(
        f"📨 <b>Xabar:</b>\n\n{msg['content']}\n\nNima qilamiz?",
        reply_markup=kb.message_actions_kb(message_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("delmsg:"))
async def delete_message_cb(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    await db.delete_message(callback.from_user.id, message_id)
    await callback.message.edit_text("🗑 Xabar o'chirildi.")
    await callback.answer()


# ---------------- SEND NOW ----------------

@router.callback_query(F.data.startswith("sendnow:"))
async def send_now_cb(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    channels = await db.get_channels(callback.from_user.id)
    if not channels:
        await callback.answer("Avval kanal qo'shing!", show_alert=True)
        return
    await callback.answer("Yuborilmoqda...")
    success, failed = await sch.broadcast_message(callback.from_user.id, message_id)
    await callback.message.answer(
        f"✅ Yuborildi: {success} ta kanalga\n❌ Xatolik: {failed} ta kanalda"
    )


# ---------------- SCHEDULE ONCE ----------------

@router.callback_query(F.data.startswith("schedonce:"))
async def schedule_once_start(callback: CallbackQuery, state: FSMContext):
    message_id = int(callback.data.split(":")[1])
    await state.update_data(message_id=message_id)
    await state.set_state(ScheduleOnce.waiting_datetime)
    await callback.message.answer(
        "Qaysi sanada va vaqtda yuborilsin?\n"
        "Formatda kiriting: <code>YYYY-MM-DD HH:MM</code>\n"
        "Masalan: <code>2026-09-01 14:30</code>",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(ScheduleOnce.waiting_datetime)
async def schedule_once_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id = data.get("message_id")
    try:
        run_at = datetime.strptime(message.text.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        await message.answer("Format noto'g'ri. Masalan: 2026-09-01 14:30")
        return
    if run_at <= datetime.now():
        await message.answer("Bu vaqt allaqachon o'tib ketgan. Kelajakdagi vaqtni kiriting.")
        return

    job_id = sch.schedule_once(message.from_user.id, message_id, run_at)
    await db.add_scheduled_job(
        message.from_user.id, message_id, "once",
        run_at=run_at.isoformat(), apscheduler_job_id=job_id,
    )
    await state.clear()
    await message.answer(
        f"✅ Rejalashtirildi! {run_at.strftime('%Y-%m-%d %H:%M')} da barcha kanallaringizga yuboriladi.",
        reply_markup=kb.main_menu(),
    )


# ---------------- SCHEDULE INTERVAL ----------------

@router.callback_query(F.data.startswith("schedint:"))
async def schedule_interval_start(callback: CallbackQuery, state: FSMContext):
    message_id = int(callback.data.split(":")[1])
    await state.update_data(message_id=message_id)
    await state.set_state(ScheduleInterval.waiting_minutes)
    await callback.message.answer(
        "Necha daqiqada bir marta takrorlanib yuborilsin?\n"
        "Masalan: <code>60</code> (har soatda), <code>1440</code> (har kuni)",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(ScheduleInterval.waiting_minutes)
async def schedule_interval_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id = data.get("message_id")
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, faqat son kiriting (daqiqalarda).")
        return
    minutes = int(message.text.strip())
    if minutes < 1:
        await message.answer("Kamida 1 daqiqa bo'lishi kerak.")
        return

    job_id = sch.schedule_interval(message.from_user.id, message_id, minutes)
    await db.add_scheduled_job(
        message.from_user.id, message_id, "interval",
        interval_minutes=minutes, apscheduler_job_id=job_id,
    )
    await state.clear()
    await message.answer(
        f"✅ Rejalashtirildi! Har {minutes} daqiqada barcha kanallaringizga yuboriladi.\n"
        "To'xtatish uchun '🗓 Rejalarim' bo'limiga kiring.",
        reply_markup=kb.main_menu(),
    )


# ---------------- SCHEDULED JOBS LIST ----------------

@router.message(F.text == "🗓 Rejalarim")
async def list_scheduled(message: Message):
    if not _check_access(message.from_user.id):
        return
    jobs = await db.get_scheduled_jobs(message.from_user.id)
    if not jobs:
        await message.answer("Sizda hali rejalashtirilgan yuborish yo'q.")
        return
    await message.answer(
        "Rejalar ro'yxati (bekor qilish uchun bosing):",
        reply_markup=kb.scheduled_jobs_kb(jobs),
    )


@router.callback_query(F.data.startswith("deljob:"))
async def delete_job_cb(callback: CallbackQuery):
    job_row_id = int(callback.data.split(":")[1])
    row = await db.delete_scheduled_job(callback.from_user.id, job_row_id)
    if row and row.get("apscheduler_job_id"):
        sch.remove_job(row["apscheduler_job_id"])
    await callback.message.edit_text("🗑 Reja bekor qilindi.")
    await callback.answer()
