import logging
import time
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

import database as db
import keyboards as kb
import scheduler as sch
import userbot as ub
from states import AddMessage, ScheduleOnce, ScheduleInterval, LoginAccount
from config import is_allowed, MAX_ACCOUNT_SLOTS

logger = logging.getLogger(__name__)
router = Router()

# Guruhlar ro'yxatini vaqtincha keshlash (Telethon so'rovlarini kamaytirish uchun)
_groups_cache: dict[tuple[int, int], tuple[float, list]] = {}
_CACHE_TTL = 300  # 5 daqiqa


def _check_access(user_id: int) -> bool:
    return is_allowed(user_id)


async def _get_cached_groups(owner_id: int, slot: int):
    key = (owner_id, slot)
    now = time.time()
    if key in _groups_cache and now - _groups_cache[key][0] < _CACHE_TTL:
        return _groups_cache[key][1]
    groups = await ub.list_groups(owner_id, slot)
    if groups is not None:
        _groups_cache[key] = (now, groups)
    return groups


# ---------------- START ----------------

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    if not _check_access(message.from_user.id):
        await message.answer("Kechirasiz, sizda bu botdan foydalanish huquqi yo'q.")
        return
    await message.answer(
        "Assalomu alaykum! 👋\n\n"
        "Men orqali shaxsiy akkountlaringizdan guruhlarga avtomatik xabar yubora olasiz.\n\n"
        "1️⃣ Avval '🔑 Akkaunt ulash' orqali akkountingizni ulang\n"
        "2️⃣ '➕ Kanal qo'shish' orqali qaysi guruhlarga yuborilishini belgilang\n"
        "3️⃣ '📝 Xabar qo'shish' va yuboring yoki rejalashtiring",
        reply_markup=kb.main_menu(),
    )


@router.message(F.text == "❌ Bekor qilish")
async def cancel_any(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data.get("login_slot")
    if slot:
        ub.cancel_login(message.from_user.id, slot)
    await state.clear()
    await message.answer("Bekor qilindi.", reply_markup=kb.main_menu())


# ---------------- ACCOUNT LOGIN ----------------

@router.message(F.text == "🔑 Akkaunt ulash")
async def login_start(message: Message):
    if not _check_access(message.from_user.id):
        return
    accounts = await db.get_accounts(message.from_user.id)
    await message.answer(
        f"Qaysi slotga akkaunt ulaymiz? (jami {MAX_ACCOUNT_SLOTS} ta slot mavjud)",
        reply_markup=kb.account_slots_kb(accounts, "acclogin"),
    )


@router.callback_query(F.data.startswith("acclogin:"))
async def login_pick_slot(callback: CallbackQuery, state: FSMContext):
    slot = int(callback.data.split(":")[1])
    await state.update_data(login_slot=slot)
    await state.set_state(LoginAccount.waiting_phone)
    await callback.message.answer(
        f"{slot}-slot uchun telefon raqamini kiriting (masalan: +998901234567):",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(LoginAccount.waiting_phone)
async def login_receive_phone(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data["login_slot"]
    phone = message.text.strip()
    try:
        await ub.start_login(message.from_user.id, slot, phone)
    except Exception as e:
        await message.answer(f"Xatolik: {e}\nQaytadan urinib ko'ring yoki bekor qiling.")
        return
    await state.update_data(login_phone=phone)
    await state.set_state(LoginAccount.waiting_code)
    await message.answer(
        "📩 Telegram'dan SMS/xabar orqali kod keldi. Kodni shu yerga kiriting "
        "(agar kod 1 2 3 4 5 ko'rinishida bo'lsa, faqat raqamlarni yozing, masalan: 12345):",
        reply_markup=kb.cancel_kb(),
    )


@router.message(LoginAccount.waiting_code)
async def login_receive_code(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data["login_slot"]
    code = message.text.strip().replace(" ", "")
    try:
        result = await ub.confirm_code(message.from_user.id, slot, code)
    except Exception as e:
        await message.answer(f"Xatolik: {e}\nKodni qaytadan kiriting yoki bekor qiling.")
        return

    if result == "need_password":
        await state.set_state(LoginAccount.waiting_password)
        await message.answer("Bu akkauntda 2 bosqichli parol (2FA) yoqilgan. Parolni kiriting:")
        return

    await state.clear()
    await message.answer(
        f"✅ {slot}-akkaunt muvaffaqiyatli ulandi!",
        reply_markup=kb.main_menu(),
    )


@router.message(LoginAccount.waiting_password)
async def login_receive_password(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data["login_slot"]
    password = message.text
    try:
        await ub.confirm_password(message.from_user.id, slot, password)
    except Exception as e:
        await message.answer(f"Xatolik: {e}\nParolni qaytadan kiriting yoki bekor qiling.")
        return
    await state.clear()
    await message.answer(
        f"✅ {slot}-akkaunt muvaffaqiyatli ulandi!",
        reply_markup=kb.main_menu(),
    )


@router.message(F.text == "📡 Akkauntlarim")
async def list_accounts(message: Message):
    if not _check_access(message.from_user.id):
        return
    accounts = await db.get_accounts(message.from_user.id)
    if not accounts:
        await message.answer("Hali hech qanday akkaunt ulanmagan. '🔑 Akkaunt ulash' orqali ulang.")
        return
    text = "📡 <b>Ulangan akkauntlar</b>:\n\n"
    for a in accounts:
        text += f"{a['slot']}-slot: {a['display_name']} ({a['phone']})\n"
    text += "\nO'chirish uchun quyidagilardan birini bosing:"
    await message.answer(text, reply_markup=kb.account_remove_kb(accounts))


@router.callback_query(F.data.startswith("rmacc:"))
async def remove_account_cb(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    await db.remove_account(callback.from_user.id, slot)
    _groups_cache.pop((callback.from_user.id, slot), None)
    await callback.message.edit_text(f"✅ {slot}-akkaunt uzildi va o'chirildi.")
    await callback.answer()


# ---------------- ADD CHANNEL (guruh tanlash) ----------------

@router.message(F.text == "➕ Kanal qo'shish")
async def add_channel_start(message: Message):
    if not _check_access(message.from_user.id):
        return
    accounts = await db.get_accounts(message.from_user.id)
    if not accounts:
        await message.answer("Avval '🔑 Akkaunt ulash' orqali akkaunt ulang.")
        return
    if len(accounts) == 1:
        await _show_groups_page(message.chat.id, message.from_user.id, accounts[0]["slot"], 0, message=message)
    else:
        await message.answer("Qaysi akkaunt bo'yicha guruh tanlaymiz?", reply_markup=kb.account_slots_kb(accounts, "addch"))


@router.callback_query(F.data.startswith("addch:"))
async def add_channel_pick_account(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    await _show_groups_page(callback.message.chat.id, callback.from_user.id, slot, 0, callback_msg=callback.message)
    await callback.answer()


async def _show_groups_page(chat_id, owner_id, slot, page, message: Message = None, callback_msg: Message = None):
    groups = await _get_cached_groups(owner_id, slot)
    if groups is None:
        text = "Bu akkaunt sessiyasi topilmadi. Qaytadan ulang ('🔑 Akkaunt ulash')."
        if message:
            await message.answer(text)
        elif callback_msg:
            await callback_msg.answer(text)
        return
    if not groups:
        text = "Bu akkaunt hech qanday guruhga a'zo emas."
        if message:
            await message.answer(text)
        elif callback_msg:
            await callback_msg.answer(text)
        return

    saved = await db.get_ub_channels(owner_id, slot)
    selected_ids = {s["chat_id"] for s in saved}
    text = f"{slot}-akkaunt guruhlari (☑ = tanlangan). Kerakli guruhlarni belgilang:"
    keyboard = kb.groups_multiselect_kb(groups, selected_ids, slot, page)

    if message:
        await message.answer(text, reply_markup=keyboard)
    elif callback_msg:
        await callback_msg.answer(text, reply_markup=keyboard)


@router.callback_query(F.data.startswith("tgl:"))
async def toggle_group_cb(callback: CallbackQuery):
    _, slot, chat_id, page = callback.data.split(":")
    slot, chat_id, page = int(slot), int(chat_id), int(page)

    groups = await _get_cached_groups(callback.from_user.id, slot)
    title = next((g["title"] for g in groups if g["chat_id"] == chat_id), str(chat_id)) if groups else str(chat_id)

    added = await db.toggle_ub_channel(callback.from_user.id, slot, chat_id, title)

    saved = await db.get_ub_channels(callback.from_user.id, slot)
    selected_ids = {s["chat_id"] for s in saved}
    try:
        await callback.message.edit_reply_markup(
            reply_markup=kb.groups_multiselect_kb(groups, selected_ids, slot, page)
        )
    except Exception:
        pass
    await callback.answer("✅ Qo'shildi" if added else "❌ Olib tashlandi")


@router.callback_query(F.data.startswith("gpage:"))
async def group_page_cb(callback: CallbackQuery):
    _, slot, page = callback.data.split(":")
    slot, page = int(slot), int(page)
    groups = await _get_cached_groups(callback.from_user.id, slot)
    saved = await db.get_ub_channels(callback.from_user.id, slot)
    selected_ids = {s["chat_id"] for s in saved}
    try:
        await callback.message.edit_reply_markup(
            reply_markup=kb.groups_multiselect_kb(groups, selected_ids, slot, page)
        )
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("gdone:"))
async def group_done_cb(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    saved = await db.get_ub_channels(callback.from_user.id, slot)
    await callback.message.answer(
        f"✅ Saqlandi. {slot}-akkaunt uchun jami {len(saved)} ta guruh tanlangan.",
        reply_markup=kb.main_menu(),
    )
    await callback.answer()


# ---------------- REMOVE CHANNEL ----------------

@router.message(F.text == "➖ Kanal chiqarish")
async def remove_channel_list(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_ub_channels(message.from_user.id)
    if not channels:
        await message.answer("Sizda hali tanlangan guruh yo'q.")
        return
    await message.answer("O'chirmoqchi bo'lgan guruhni tanlang:", reply_markup=kb.ub_channels_remove_kb(channels))


@router.callback_query(F.data.startswith("delubch:"))
async def remove_ub_channel_cb(callback: CallbackQuery):
    row_id = int(callback.data.split(":")[1])
    await db.remove_ub_channel(callback.from_user.id, row_id)
    await callback.message.edit_text("✅ Guruh ro'yxatdan o'chirildi.")
    await callback.answer()


# ---------------- LIST CHANNELS ----------------

@router.message(F.text == "📋 Kanallarim")
async def list_channels(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_ub_channels(message.from_user.id)
    if not channels:
        await message.answer("Sizda hali tanlangan guruh yo'q.")
        return
    text = "📋 <b>Tanlangan guruhlar</b>:\n\n"
    for i, ch in enumerate(channels, 1):
        text += f"{i}. [{ch['slot']}-akk] {ch['title'] or ch['chat_id']}\n"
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
    await db.add_message(message.from_user.id, message.text)
    await state.clear()
    await message.answer(
        "✅ Xabar saqlandi. Uni '📨 Xabarlarim' bo'limidan tanlab yuborishingiz mumkin.",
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


async def _get_connected_accounts(owner_id: int):
    accounts = await db.get_accounts(owner_id)
    return [a for a in accounts if a.get("session_string")]


# ---------------- SEND NOW (avval akkaunt tanlanadi) ----------------

@router.callback_query(F.data.startswith("sendnow:"))
async def send_now_pick_account(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    accounts = await _get_connected_accounts(callback.from_user.id)
    if not accounts:
        await callback.answer("Avval akkaunt ulang!", show_alert=True)
        return
    if len(accounts) == 1:
        await _do_send_now(callback, message_id, accounts[0]["slot"])
        return
    await callback.message.answer(
        "Qaysi akkaunt orqali yuboramiz?",
        reply_markup=kb.account_pick_for_action_kb(accounts, "sendnow", message_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dosendnow:"))
async def do_send_now_cb(callback: CallbackQuery):
    _, message_id, slot = callback.data.split(":")
    await _do_send_now(callback, int(message_id), int(slot))


async def _do_send_now(callback: CallbackQuery, message_id: int, slot: int):
    channels = await db.get_ub_channels(callback.from_user.id, slot)
    if not channels:
        await callback.answer("Bu akkaunt uchun guruh tanlanmagan!", show_alert=True)
        return
    await callback.answer("Yuborilmoqda... Bu bir necha daqiqa vaqt olishi mumkin.")
    success, failed = await sch.broadcast_message(callback.from_user.id, message_id, slot)
    await callback.message.answer(
        f"✅ Yuborildi: {success} ta guruhga\n❌ Xatolik: {failed} ta guruhda"
    )


# ---------------- SCHEDULE ONCE ----------------

@router.callback_query(F.data.startswith("schedonce:"))
async def schedule_once_pick_account(callback: CallbackQuery, state: FSMContext):
    message_id = int(callback.data.split(":")[1])
    accounts = await _get_connected_accounts(callback.from_user.id)
    if not accounts:
        await callback.answer("Avval akkaunt ulang!", show_alert=True)
        return
    if len(accounts) == 1:
        await _ask_schedule_once_datetime(callback.message, state, message_id, accounts[0]["slot"])
        await callback.answer()
        return
    await callback.message.answer(
        "Qaysi akkaunt orqali rejalashtiramiz?",
        reply_markup=kb.account_pick_for_action_kb(accounts, "schedonce", message_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("doschedonce:"))
async def do_schedule_once_pick(callback: CallbackQuery, state: FSMContext):
    _, message_id, slot = callback.data.split(":")
    await _ask_schedule_once_datetime(callback.message, state, int(message_id), int(slot))
    await callback.answer()


async def _ask_schedule_once_datetime(message: Message, state: FSMContext, message_id: int, slot: int):
    await state.update_data(message_id=message_id, account_slot=slot)
    await state.set_state(ScheduleOnce.waiting_datetime)
    await message.answer(
        "Qaysi sanada va vaqtda yuborilsin?\nFormatda kiriting: <code>YYYY-MM-DD HH:MM</code>\n"
        "Masalan: <code>2026-09-01 14:30</code>",
        reply_markup=kb.cancel_kb(),
    )


@router.message(ScheduleOnce.waiting_datetime)
async def schedule_once_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id = data.get("message_id")
    slot = data.get("account_slot", 1)
    try:
        run_at = datetime.strptime(message.text.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        await message.answer("Format noto'g'ri. Masalan: 2026-09-01 14:30")
        return
    if run_at <= datetime.now():
        await message.answer("Bu vaqt allaqachon o'tib ketgan. Kelajakdagi vaqtni kiriting.")
        return

    job_id = sch.schedule_once(message.from_user.id, message_id, run_at, slot)
    await db.add_scheduled_job(
        message.from_user.id, message_id, "once",
        run_at=run_at.isoformat(), apscheduler_job_id=job_id, account_slot=slot,
    )
    await state.clear()
    await message.answer(
        f"✅ Rejalashtirildi! {run_at.strftime('%Y-%m-%d %H:%M')} da {slot}-akkaunt orqali yuboriladi.",
        reply_markup=kb.main_menu(),
    )


# ---------------- SCHEDULE INTERVAL ----------------

@router.callback_query(F.data.startswith("schedint:"))
async def schedule_interval_pick_account(callback: CallbackQuery, state: FSMContext):
    message_id = int(callback.data.split(":")[1])
    accounts = await _get_connected_accounts(callback.from_user.id)
    if not accounts:
        await callback.answer("Avval akkaunt ulang!", show_alert=True)
        return
    if len(accounts) == 1:
        await _ask_schedule_interval_minutes(callback.message, state, message_id, accounts[0]["slot"])
        await callback.answer()
        return
    await callback.message.answer(
        "Qaysi akkaunt orqali rejalashtiramiz?",
        reply_markup=kb.account_pick_for_action_kb(accounts, "schedint", message_id),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("doschedint:"))
async def do_schedule_interval_pick(callback: CallbackQuery, state: FSMContext):
    _, message_id, slot = callback.data.split(":")
    await _ask_schedule_interval_minutes(callback.message, state, int(message_id), int(slot))
    await callback.answer()


async def _ask_schedule_interval_minutes(message: Message, state: FSMContext, message_id: int, slot: int):
    await state.update_data(message_id=message_id, account_slot=slot)
    await state.set_state(ScheduleInterval.waiting_minutes)
    await message.answer(
        "Necha daqiqada bir marta takrorlanib yuborilsin?\n"
        "Tavsiya: kamida 30 daqiqa (xavfsizlik uchun).\n"
        "Masalan: <code>30</code>, <code>40</code>, <code>60</code>",
        reply_markup=kb.cancel_kb(),
    )


@router.message(ScheduleInterval.waiting_minutes)
async def schedule_interval_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id = data.get("message_id")
    slot = data.get("account_slot", 1)
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, faqat son kiriting (daqiqalarda).")
        return
    minutes = int(message.text.strip())
    if minutes < 15:
        await message.answer(
            "⚠️ 15 daqiqadan kamroq oraliq akkaunt uchun xavfli bo'lishi mumkin. "
            "Kamida 15 daqiqa kiriting (30-40 tavsiya etiladi)."
        )
        return

    job_id = sch.schedule_interval(message.from_user.id, message_id, minutes, slot)
    await db.add_scheduled_job(
        message.from_user.id, message_id, "interval",
        interval_minutes=minutes, apscheduler_job_id=job_id, account_slot=slot,
    )
    await state.clear()
    await message.answer(
        f"✅ Rejalashtirildi! Har {minutes} daqiqada {slot}-akkaunt orqali yuboriladi.\n"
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
