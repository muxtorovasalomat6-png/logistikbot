import logging
import time
from datetime import datetime

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

import database as db
import keyboards as kb
import scheduler as sch
import userbot as ub
from states import AddChannel, AddMessage, ScheduleOnce, ScheduleInterval, LoginAccount, ImportSession
from config import is_allowed, MAX_ACCOUNT_SLOTS

logger = logging.getLogger(__name__)
router = Router()

_groups_cache: dict[tuple[int, int], tuple[float, list]] = {}
_CACHE_TTL = 300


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
        "Assalomu alaykum! \n\n"
        "Ikki xil yo'l bilan xabar yubora olasiz:\n\n"
        "Bot orqali - botni kanalingizga admin qilib qo'shasiz ('Bot: Kanal qo'shish')\n"
        "Shaxsiy akkaunt orqali - akkountingizni ulaysiz ('Akkaunt ulash'), "
        "so'ng a'zo bo'lgan guruhlarni tanlaysiz ('Guruh qo'shish')\n\n"
        "Keyin 'Xabar qo'shish' orqali matningizni kiritib, xohlagan manba orqali yuborasiz yoki rejalashtirasiz.",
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


# ================= BOT-ADMIN KANALLAR =================

@router.message(F.text == "🤖 Bot: Kanal qo'shish")
async def add_channel_start(message: Message, state: FSMContext):
    if not _check_access(message.from_user.id):
        return
    await state.set_state(AddChannel.waiting_forward)
    await message.answer(
        "1) Meni kanalingizga admin qilib qo'shing (xabar yuborish huquqi bilan).\n"
        "2) Shu kanaldan istalgan bir xabarni menga forward qiling (yoki @username yuboring).",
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
        try:
            chat = await bot.get_chat(message.text.strip())
            chat_id = chat.id
            title = chat.title
        except Exception as e:
            await message.answer(f"Kanal topilmadi yoki botga ruxsat yo'q: {e}")
            return
    else:
        await message.answer("Iltimos, kanaldan xabarni forward qiling yoki @username yuboring.")
        return

    try:
        member = await bot.get_chat_member(chat_id, bot.id)
        if member.status not in ("administrator", "creator"):
            await message.answer("Men hali bu kanalda admin emasman. Admin qilib qo'shib, qaytadan urinib ko'ring.")
            return
    except Exception as e:
        await message.answer(f"Kanalni tekshirib bo'lmadi: {e}")
        return

    await db.add_channel(message.from_user.id, chat_id, title or str(chat_id))
    await state.clear()
    await message.answer(f"Kanal qo'shildi: {title or chat_id}", reply_markup=kb.main_menu())


@router.message(F.text == "🤖 Bot: Kanal chiqarish")
async def remove_channel_list(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_channels(message.from_user.id)
    if not channels:
        await message.answer("Sizda bot admin bo'lgan kanal yo'q.")
        return
    await message.answer("O'chirmoqchi bo'lgan kanalni tanlang:", reply_markup=kb.channels_remove_kb(channels))


@router.callback_query(F.data.startswith("delch:"))
async def remove_channel_cb(callback: CallbackQuery):
    channel_row_id = int(callback.data.split(":")[1])
    await db.remove_channel(callback.from_user.id, channel_row_id)
    await callback.message.edit_text("Kanal ro'yxatdan o'chirildi.")
    await callback.answer()


# ================= USERBOT AKKAUNT ULASH =================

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
    await callback.message.answer(
        f"{slot}-slot uchun qanday usulda ulaymiz?\n\n"
        "Telefon + SMS kod - bot serveridan to'g'ridan-to'g'ri login qiladi.\n"
        "Session string - o'zingiz kompyuteringizda tayyorlab, shu yerga joylaysiz (tavsiya etiladi).",
        reply_markup=kb.login_method_kb(slot),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("loginphone:"))
async def login_choose_phone(callback: CallbackQuery, state: FSMContext):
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
    await message.answer("Kod keldi. Kodni shu yerga kiriting (faqat raqamlar, masalan: 12345):", reply_markup=kb.cancel_kb())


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
        await message.answer("2 bosqichli parol (2FA) yoqilgan. Parolni kiriting:")
        return

    await state.clear()
    await message.answer(f"{slot}-akkaunt muvaffaqiyatli ulandi!", reply_markup=kb.main_menu())


@router.message(LoginAccount.waiting_password)
async def login_receive_password(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data["login_slot"]
    try:
        await ub.confirm_password(message.from_user.id, slot, message.text)
    except Exception as e:
        await message.answer(f"Xatolik: {e}\nParolni qaytadan kiriting yoki bekor qiling.")
        return
    await state.clear()
    await message.answer(f"{slot}-akkaunt muvaffaqiyatli ulandi!", reply_markup=kb.main_menu())


@router.callback_query(F.data.startswith("loginsession:"))
async def login_choose_session(callback: CallbackQuery, state: FSMContext):
    slot = int(callback.data.split(":")[1])
    await state.update_data(login_slot=slot)
    await state.set_state(ImportSession.waiting_string)
    await callback.message.answer(
        f"{slot}-slot uchun session string'ni joylang (generate_session.py skripti orqali tayyorlangan):",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(ImportSession.waiting_string)
async def import_session_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    slot = data["login_slot"]
    try:
        display_name = await ub.import_session_string(message.from_user.id, slot, message.text)
    except Exception as e:
        await message.answer(f"Xatolik: {e}\nQaytadan joylang yoki bekor qiling.")
        return
    await state.clear()
    await message.answer(f"{slot}-akkaunt muvaffaqiyatli ulandi: {display_name}", reply_markup=kb.main_menu())


@router.message(F.text == "📡 Akkauntlarim")
async def list_accounts(message: Message):
    if not _check_access(message.from_user.id):
        return
    accounts = await db.get_accounts(message.from_user.id)
    if not accounts:
        await message.answer("Hali hech qanday akkaunt ulanmagan.")
        return
    text = "Ulangan akkauntlar:\n\n"
    for a in accounts:
        text += f"{a['slot']}-slot: {a['display_name']} ({a['phone']})\n"
    await message.answer(text, reply_markup=kb.account_remove_kb(accounts))


@router.callback_query(F.data.startswith("rmacc:"))
async def remove_account_cb(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    await db.remove_account(callback.from_user.id, slot)
    _groups_cache.pop((callback.from_user.id, slot), None)
    await callback.message.edit_text(f"{slot}-akkaunt uzildi va o'chirildi.")
    await callback.answer()


# ================= USERBOT GURUHLAR =================

@router.message(F.text == "👤 Guruh qo'shish")
async def add_group_start(message: Message):
    if not _check_access(message.from_user.id):
        return
    accounts = await db.get_accounts(message.from_user.id)
    if not accounts:
        await message.answer("Avval 'Akkaunt ulash' orqali akkaunt ulang.")
        return
    if len(accounts) == 1:
        await _show_groups_page(message.from_user.id, accounts[0]["slot"], 0, message=message)
    else:
        await message.answer("Qaysi akkaunt bo'yicha guruh tanlaymiz?", reply_markup=kb.account_slots_kb(accounts, "addch"))


@router.callback_query(F.data.startswith("addch:"))
async def add_group_pick_account(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    await _show_groups_page(callback.from_user.id, slot, 0, callback_msg=callback.message)
    await callback.answer()


async def _show_groups_page(owner_id, slot, page, message: Message = None, callback_msg: Message = None):
    groups = await _get_cached_groups(owner_id, slot)
    target = message or callback_msg
    if groups is None:
        await target.answer("Bu akkaunt sessiyasi topilmadi. Qaytadan ulang.")
        return
    if not groups:
        await target.answer("Bu akkaunt hech qanday guruhga a'zo emas.")
        return

    saved = await db.get_ub_channels(owner_id, slot)
    selected_ids = {s["chat_id"] for s in saved}
    text = f"{slot}-akkaunt guruhlari. Kerakli guruhlarni belgilang:"
    await target.answer(text, reply_markup=kb.groups_multiselect_kb(groups, selected_ids, slot, page))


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
        await callback.message.edit_reply_markup(reply_markup=kb.groups_multiselect_kb(groups, selected_ids, slot, page))
    except Exception:
        pass
    await callback.answer("Qo'shildi" if added else "Olib tashlandi")


@router.callback_query(F.data.startswith("gpage:"))
async def group_page_cb(callback: CallbackQuery):
    _, slot, page = callback.data.split(":")
    slot, page = int(slot), int(page)
    groups = await _get_cached_groups(callback.from_user.id, slot)
    saved = await db.get_ub_channels(callback.from_user.id, slot)
    selected_ids = {s["chat_id"] for s in saved}
    try:
        await callback.message.edit_reply_markup(reply_markup=kb.groups_multiselect_kb(groups, selected_ids, slot, page))
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("gdone:"))
async def group_done_cb(callback: CallbackQuery):
    slot = int(callback.data.split(":")[1])
    saved = await db.get_ub_channels(callback.from_user.id, slot)
    await callback.message.answer(f"Saqlandi. {slot}-akkaunt uchun jami {len(saved)} ta guruh tanlangan.", reply_markup=kb.main_menu())
    await callback.answer()


@router.message(F.text == "👤 Guruh chiqarish")
async def remove_ub_channel_list(message: Message):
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
    await callback.message.edit_text("Guruh ro'yxatdan o'chirildi.")
    await callback.answer()


# ================= UMUMIY RO'YXAT =================

@router.message(F.text == "📋 Hammasi ro'yxati")
async def list_all_targets(message: Message):
    if not _check_access(message.from_user.id):
        return
    channels = await db.get_channels(message.from_user.id)
    ub_channels = await db.get_ub_channels(message.from_user.id)

    text = ""
    if channels:
        text += "Bot admin kanallari:\n"
        for i, ch in enumerate(channels, 1):
            text += f"{i}. {ch['title'] or ch['chat_id']}\n"
        text += "\n"
    if ub_channels:
        text += "Userbot guruhlari:\n"
        for i, ch in enumerate(ub_channels, 1):
            text += f"{i}. [{ch['slot']}-akk] {ch['title'] or ch['chat_id']}\n"

    if not text:
        text = "Hali hech qanday kanal/guruh qo'shilmagan."
    await message.answer(text)


# ================= XABARLAR =================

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
    await message.answer("Xabar saqlandi. 'Xabarlarim' bo'limidan tanlab yuborishingiz mumkin.", reply_markup=kb.main_menu())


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
    await callback.message.answer(f"Xabar:\n\n{msg['content']}\n\nNima qilamiz?", reply_markup=kb.message_actions_kb(message_id))
    await callback.answer()


@router.callback_query(F.data.startswith("delmsg:"))
async def delete_message_cb(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    await db.delete_message(callback.from_user.id, message_id)
    await callback.message.edit_text("Xabar o'chirildi.")
    await callback.answer()


async def _get_connected_accounts(owner_id: int):
    accounts = await db.get_accounts(owner_id)
    return [a for a in accounts if a.get("session_string")]


async def _show_target_picker(callback: CallbackQuery, action: str, message_id: int):
    channels = await db.get_channels(callback.from_user.id)
    accounts = await _get_connected_accounts(callback.from_user.id)
    if not channels and not accounts:
        await callback.answer("Avval kanal (bot) yoki akkaunt (guruh) qo'shing!", show_alert=True)
        return
    await callback.message.answer("Qaysi manba orqali yuboramiz?", reply_markup=kb.target_pick_kb(action, message_id, bool(channels), accounts))
    await callback.answer()


# ---- SEND NOW ----

@router.callback_query(F.data.startswith("sendnow:"))
async def send_now_entry(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    await _show_target_picker(callback, "sendnow", message_id)


@router.callback_query(F.data.startswith("tgtsendnow:"))
async def do_send_now(callback: CallbackQuery):
    _, message_id, method, slot = callback.data.split(":")
    message_id, slot = int(message_id), int(slot)
    await callback.answer("Yuborilmoqda...")
    success, failed = await sch.broadcast_message(callback.from_user.id, message_id, method, slot)
    await callback.message.answer(f"Yuborildi: {success} ta\nXatolik: {failed} ta")


# ---- SCHEDULE ONCE ----

@router.callback_query(F.data.startswith("schedonce:"))
async def schedule_once_entry(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    await _show_target_picker(callback, "schedonce", message_id)


@router.callback_query(F.data.startswith("tgtschedonce:"))
async def do_schedule_once_pick(callback: CallbackQuery, state: FSMContext):
    _, message_id, method, slot = callback.data.split(":")
    await state.update_data(message_id=int(message_id), method=method, account_slot=int(slot))
    await state.set_state(ScheduleOnce.waiting_datetime)
    await callback.message.answer(
        "Qaysi sanada va vaqtda yuborilsin?\nFormat: YYYY-MM-DD HH:MM\nMasalan: 2026-09-01 14:30",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(ScheduleOnce.waiting_datetime)
async def schedule_once_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id, method, slot = data.get("message_id"), data.get("method", "bot"), data.get("account_slot", 1)
    try:
        run_at = datetime.strptime(message.text.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        await message.answer("Format noto'g'ri. Masalan: 2026-09-01 14:30")
        return
    if run_at <= datetime.now():
        await message.answer("Bu vaqt allaqachon o'tib ketgan. Kelajakdagi vaqtni kiriting.")
        return

    job_id = sch.schedule_once(message.from_user.id, message_id, run_at, method, slot)
    await db.add_scheduled_job(message.from_user.id, message_id, "once", run_at=run_at.isoformat(), apscheduler_job_id=job_id, method=method, account_slot=slot)
    await state.clear()
    await message.answer(f"Rejalashtirildi! {run_at.strftime('%Y-%m-%d %H:%M')} da yuboriladi.", reply_markup=kb.main_menu())


# ---- SCHEDULE INTERVAL ----

@router.callback_query(F.data.startswith("schedint:"))
async def schedule_interval_entry(callback: CallbackQuery):
    message_id = int(callback.data.split(":")[1])
    await _show_target_picker(callback, "schedint", message_id)


@router.callback_query(F.data.startswith("tgtschedint:"))
async def do_schedule_interval_pick(callback: CallbackQuery, state: FSMContext):
    _, message_id, method, slot = callback.data.split(":")
    await state.update_data(message_id=int(message_id), method=method, account_slot=int(slot))
    await state.set_state(ScheduleInterval.waiting_minutes)
    await callback.message.answer(
        "Necha daqiqada bir marta takrorlanib yuborilsin?\nTavsiya: kamida 30 daqiqa.\nMasalan: 30, 40, 60",
        reply_markup=kb.cancel_kb(),
    )
    await callback.answer()


@router.message(ScheduleInterval.waiting_minutes)
async def schedule_interval_receive(message: Message, state: FSMContext):
    data = await state.get_data()
    message_id, method, slot = data.get("message_id"), data.get("method", "bot"), data.get("account_slot", 1)
    if not message.text.strip().isdigit():
        await message.answer("Iltimos, faqat son kiriting (daqiqalarda).")
        return
    minutes = int(message.text.strip())

    if method == "ub":
        if minutes < 15:
            await message.answer("Userbot uchun kamida 15 daqiqa kiriting (30-40 tavsiya etiladi).")
            return
    else:
        if minutes < 1:
            await message.answer("Kamida 1 daqiqa bo'lishi kerak.")
            return

    job_id = sch.schedule_interval(message.from_user.id, message_id, minutes, method, slot)
    await db.add_scheduled_job(message.from_user.id, message_id, "interval", interval_minutes=minutes, apscheduler_job_id=job_id, method=method, account_slot=slot)
    await state.clear()
    await message.answer(f"Rejalashtirildi! Har {minutes} daqiqada yuboriladi.", reply_markup=kb.main_menu())


# ================= REJALAR =================

@router.message(F.text == "🗓 Rejalarim")
async def list_scheduled(message: Message):
    if not _check_access(message.from_user.id):
        return
    jobs = await db.get_scheduled_jobs(message.from_user.id)
    if not jobs:
        await message.answer("Sizda hali rejalashtirilgan yuborish yo'q.")
        return
    await message.answer("Rejalar ro'yxati (bekor qilish uchun bosing):", reply_markup=kb.scheduled_jobs_kb(jobs))


@router.callback_query(F.data.startswith("deljob:"))
async def delete_job_cb(callback: CallbackQuery):
    job_row_id = int(callback.data.split(":")[1])
    row = await db.delete_scheduled_job(callback.from_user.id, job_row_id)
    if row and row.get("apscheduler_job_id"):
        sch.remove_job(row["apscheduler_job_id"])
    await callback.message.edit_text("Reja bekor qilindi.")
    await callback.answer()
