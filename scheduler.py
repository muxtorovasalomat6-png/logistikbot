import logging
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

import database as db

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_bot: Bot | None = None


def setup_scheduler(bot: Bot):
    global _bot
    _bot = bot
    scheduler.start()


async def broadcast_message(owner_id: int, message_id: int) -> tuple[int, int]:
    """Berilgan xabarni owner qo'shgan barcha kanallarga yuboradi.
    Qaytaradi: (muvaffaqiyatli, xatolik) soni.
    """
    msg = await db.get_message(owner_id, message_id)
    if not msg:
        return 0, 0

    channels = await db.get_channels(owner_id)
    success, failed = 0, 0
    for ch in channels:
        try:
            await _bot.send_message(chat_id=ch["chat_id"], text=msg["content"])
            success += 1
        except (TelegramForbiddenError, TelegramBadRequest) as e:
            logger.warning(f"Yuborishda xato ({ch['chat_id']}): {e}")
            failed += 1
        except Exception as e:
            logger.warning(f"Kutilmagan xato ({ch['chat_id']}): {e}")
            failed += 1
    return success, failed


async def _job_wrapper(owner_id: int, message_id: int):
    await broadcast_message(owner_id, message_id)


def schedule_once(owner_id: int, message_id: int, run_at: datetime) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=DateTrigger(run_date=run_at),
        args=[owner_id, message_id],
    )
    return job.id


def schedule_interval(owner_id: int, message_id: int, minutes: int) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=IntervalTrigger(minutes=minutes),
        args=[owner_id, message_id],
    )
    return job.id


def remove_job(apscheduler_job_id: str):
    try:
        scheduler.remove_job(apscheduler_job_id)
    except Exception:
        pass


async def restore_jobs():
    """Bot qayta ishga tushganda (Railway qayta o'rnatganda) rejalarni tiklaydi."""
    jobs = await db.get_all_scheduled_jobs()
    for j in jobs:
        if j["job_type"] == "interval":
            schedule_interval(j["owner_id"], j["message_id"], j["interval_minutes"])
        elif j["job_type"] == "once":
            try:
                run_at = datetime.fromisoformat(j["run_at"])
                if run_at > datetime.now():
                    schedule_once(j["owner_id"], j["message_id"], run_at)
            except Exception:
                pass
