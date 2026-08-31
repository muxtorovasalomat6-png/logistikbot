import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

import database as db
import userbot as ub

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def setup_scheduler():
    scheduler.start()


async def broadcast_message(owner_id: int, message_id: int, account_slot: int = 1):
    msg = await db.get_message(owner_id, message_id)
    if not msg:
        return 0, 0
    success, failed = await ub.broadcast_via_userbot(owner_id, account_slot, msg["content"])
    return success, failed


async def _job_wrapper(owner_id: int, message_id: int, account_slot: int):
    await broadcast_message(owner_id, message_id, account_slot)


def schedule_once(owner_id: int, message_id: int, run_at: datetime, account_slot: int = 1) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=DateTrigger(run_date=run_at),
        args=[owner_id, message_id, account_slot],
    )
    return job.id


def schedule_interval(owner_id: int, message_id: int, minutes: int, account_slot: int = 1) -> str:
    job = scheduler.add_job(
        _job_wrapper,
        trigger=IntervalTrigger(minutes=minutes),
        args=[owner_id, message_id, account_slot],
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
        slot = j.get("account_slot", 1)
        if j["job_type"] == "interval":
            schedule_interval(j["owner_id"], j["message_id"], j["interval_minutes"], slot)
        elif j["job_type"] == "once":
            try:
                run_at = datetime.fromisoformat(j["run_at"])
                if run_at > datetime.now():
                    schedule_once(j["owner_id"], j["message_id"], run_at, slot)
            except Exception:
                pass
