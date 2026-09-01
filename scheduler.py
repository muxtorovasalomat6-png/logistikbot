import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

import database as db
import userbot as ub

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_bot = None  # aiogram Bot instansi, setup_scheduler orqali beriladi


def setup_scheduler(bot):
    global _bot
    _bot = bot
    scheduler.start()


async def _broadcast_via_bot(owner_id: int, text: str):
    channels = await db.get_channels(owner_id)
    success, failed = 0, 0
    for ch in channels:
        try:
            await _bot.send_message(chat_id=ch["chat_id"], text=text)
            success += 1
        except Exception as e:
            logger.warning(f"Bot yuborishda xato ({ch['chat_id']}): {e}")
            failed += 1
    return success, failed


async def broadcast_message(owner_id: int, message_id: int, method: str = "bot", account_slot: int = 1):
    msg = await db.get_message(owner_id, message_id)
    if not msg:
        return 0, 0

    if method == "bot":
        return await _broadcast_via_bot(owner_id, msg["content"])
    else:
        return await ub.broadcast_via_userbot(owner_id, account_slot, msg["content"])


async def _job_wrapper(owner_id: int, message_id: int, method: str, account_slot: int):
    await broadcast_message(owner_id, message_id, method, account_slot)


def schedule_once(owner_id: int, message_id: int, run_at: datetime, method: str = "bot", account_slot: int = 1) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=DateTrigger(run_date=run_at),
        args=[owner_id, message_id, method, account_slot],
    )
    return job.id


def schedule_interval(owner_id: int, message_id: int, minutes: int, method: str = "bot", account_slot: int = 1) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=IntervalTrigger(minutes=minutes),
        args=[owner_id, message_id, method, account_slot],
    )
    return job.id


def remove_job(apscheduler_job_id: str):
    try:
        scheduler.remove_job(apscheduler_job_id)
    except Exception:
        pass


async def restore_jobs():
    jobs = await db.get_all_scheduled_jobs()
    for j in jobs:
        method = j.get("method", "bot")
        slot = j.get("account_slot", 1)
        if j["job_type"] == "interval":
            schedule_interval(j["owner_id"], j["message_id"], j["interval_minutes"], method, slot)
        elif j["job_type"] == "once":
            try:
                run_at = datetime.fromisoformat(j["run_at"])
                if run_at > datetime.now():
                    schedule_once(j["owner_id"], j["message_id"], run_at, method, slot)
            except Exception:
                pass
