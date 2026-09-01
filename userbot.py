"""
Shaxsiy Telegram akkauntlari (userbot) orqali guruhlarga xabar yuborishni boshqaradi.
Har bir foydalanuvchi uchun 1-3 ta akkaunt (slot) ulanishi mumkin.
Telethon session string'lari bazada saqlanadi va bot qayta ishga tushganda tiklanadi.
"""
import asyncio
import logging
import random

from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError,
    FloodWaitError,
    ChatWriteForbiddenError,
    UserBannedInChannelError,
)
from telethon.tl.types import Chat, Channel

from config import API_ID, API_HASH
import database as db

logger = logging.getLogger(__name__)

_clients: dict[tuple[int, int], TelegramClient] = {}
_pending_login: dict[tuple[int, int], dict] = {}


def _key(owner_id: int, slot: int):
    return (owner_id, slot)


async def get_client(owner_id: int, slot: int):
    k = _key(owner_id, slot)
    if k in _clients and _clients[k].is_connected():
        return _clients[k]

    account = await db.get_account(owner_id, slot)
    if not account or not account.get("session_string"):
        return None

    client = TelegramClient(StringSession(account["session_string"]), API_ID, API_HASH)
    await client.connect()
    if not await client.is_user_authorized():
        return None
    _clients[k] = client
    return client


async def restore_all_clients():
    accounts = await db.get_all_accounts()
    for acc in accounts:
        try:
            await get_client(acc["owner_id"], acc["slot"])
            logger.info(f"Userbot ulandi: owner={acc['owner_id']} slot={acc['slot']}")
        except Exception as e:
            logger.warning(f"Userbot ulanmadi (owner={acc['owner_id']} slot={acc['slot']}): {e}")


async def start_login(owner_id: int, slot: int, phone: str) -> str:
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()
    sent = await client.send_code_request(phone)
    _pending_login[_key(owner_id, slot)] = {
        "client": client,
        "phone": phone,
        "phone_code_hash": sent.phone_code_hash,
    }
    return "code_sent"


async def confirm_code(owner_id: int, slot: int, code: str) -> str:
    pending = _pending_login.get(_key(owner_id, slot))
    if not pending:
        raise RuntimeError("Login jarayoni topilmadi, qaytadan boshlang.")

    client = pending["client"]
    try:
        await client.sign_in(
            phone=pending["phone"],
            code=code,
            phone_code_hash=pending["phone_code_hash"],
        )
    except SessionPasswordNeededError:
        return "need_password"

    await _finalize_login(owner_id, slot, client, pending["phone"])
    return "ok"


async def confirm_password(owner_id: int, slot: int, password: str) -> str:
    pending = _pending_login.get(_key(owner_id, slot))
    if not pending:
        raise RuntimeError("Login jarayoni topilmadi, qaytadan boshlang.")

    client = pending["client"]
    await client.sign_in(password=password)
    await _finalize_login(owner_id, slot, client, pending["phone"])
    return "ok"


async def _finalize_login(owner_id: int, slot: int, client, phone: str):
    me = await client.get_me()
    session_string = client.session.save()
    display_name = f"{me.first_name or ''} {me.last_name or ''}".strip() or phone
    await db.save_account(owner_id, slot, phone, session_string, display_name)
    _clients[_key(owner_id, slot)] = client
    _pending_login.pop(_key(owner_id, slot), None)


def cancel_login(owner_id: int, slot: int):
    _pending_login.pop(_key(owner_id, slot), None)


async def import_session_string(owner_id: int, slot: int, session_string: str) -> str:
    """Tayyor session string'ni tekshiradi va saqlaydi. Xato bo'lsa exception chiqadi."""
    session_string = session_string.strip()
    client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
    await client.connect()
    if not await client.is_user_authorized():
        await client.disconnect()
        raise RuntimeError("Bu session string yaroqsiz yoki muddati o'tgan.")

    me = await client.get_me()
    display_name = f"{me.first_name or ''} {me.last_name or ''}".strip() or (me.phone or "Noma'lum")
    phone = f"+{me.phone}" if me.phone else ""
    await db.save_account(owner_id, slot, phone, session_string, display_name)
    _clients[_key(owner_id, slot)] = client
    return display_name


async def list_groups(owner_id: int, slot: int, limit: int = 200):
    client = await get_client(owner_id, slot)
    if not client:
        return None

    result = []
    async for dialog in client.iter_dialogs(limit=limit):
        entity = dialog.entity
        if isinstance(entity, Channel):
            if entity.megagroup:
                result.append({"chat_id": dialog.id, "title": dialog.title})
        elif isinstance(entity, Chat):
            result.append({"chat_id": dialog.id, "title": dialog.title})
    return result


async def broadcast_via_userbot(owner_id: int, slot: int, text: str,
                                 min_delay: float = 3.0, max_delay: float = 8.0):
    client = await get_client(owner_id, slot)
    if not client:
        return 0, 0

    channels = await db.get_ub_channels(owner_id, slot)
    success, failed = 0, 0

    for ch in channels:
        try:
            await client.send_message(ch["chat_id"], text)
            success += 1
        except FloodWaitError as e:
            logger.warning(f"FloodWait: {e.seconds} soniya. To'xtatildi.")
            failed += (len(channels) - success - failed)
            break
        except (ChatWriteForbiddenError, UserBannedInChannelError) as e:
            logger.warning(f"Yozish taqiqlangan ({ch['chat_id']}): {e}")
            failed += 1
        except Exception as e:
            logger.warning(f"Xato ({ch['chat_id']}): {e}")
            failed += 1

        await asyncio.sleep(random.uniform(min_delay, max_delay))

    return success, failed
