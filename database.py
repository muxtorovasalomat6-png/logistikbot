import aiosqlite
from config import DB_PATH

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    title TEXT,
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(owner_id, chat_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS scheduled_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    job_type TEXT NOT NULL,       -- 'once' yoki 'interval'
    run_at TEXT,                  -- 'once' uchun ISO datetime
    interval_minutes INTEGER,     -- 'interval' uchun daqiqalarda
    apscheduler_job_id TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(CREATE_TABLES_SQL)
        await db.commit()


# ---------- CHANNELS ----------

async def add_channel(owner_id: int, chat_id: int, title: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO channels (owner_id, chat_id, title) VALUES (?, ?, ?)",
            (owner_id, chat_id, title),
        )
        await db.commit()


async def remove_channel(owner_id: int, channel_row_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM channels WHERE id = ? AND owner_id = ?",
            (channel_row_id, owner_id),
        )
        await db.commit()


async def get_channels(owner_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM channels WHERE owner_id = ? ORDER BY added_at DESC",
            (owner_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_channel(owner_id: int, channel_row_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM channels WHERE id = ? AND owner_id = ?",
            (channel_row_id, owner_id),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


# ---------- MESSAGES ----------

async def add_message(owner_id: int, content: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO messages (owner_id, content) VALUES (?, ?)",
            (owner_id, content),
        )
        await db.commit()
        return cursor.lastrowid


async def get_messages(owner_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM messages WHERE owner_id = ? ORDER BY created_at DESC",
            (owner_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_message(owner_id: int, message_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM messages WHERE id = ? AND owner_id = ?",
            (message_id, owner_id),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def delete_message(owner_id: int, message_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM messages WHERE id = ? AND owner_id = ?",
            (message_id, owner_id),
        )
        await db.execute(
            "DELETE FROM scheduled_jobs WHERE message_id = ? AND owner_id = ?",
            (message_id, owner_id),
        )
        await db.commit()


# ---------- SCHEDULED JOBS ----------

async def add_scheduled_job(owner_id, message_id, job_type, run_at=None,
                             interval_minutes=None, apscheduler_job_id=None):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """INSERT INTO scheduled_jobs
               (owner_id, message_id, job_type, run_at, interval_minutes, apscheduler_job_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (owner_id, message_id, job_type, run_at, interval_minutes, apscheduler_job_id),
        )
        await db.commit()
        return cursor.lastrowid


async def get_scheduled_jobs(owner_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """SELECT sj.*, m.content as message_content
               FROM scheduled_jobs sj
               JOIN messages m ON m.id = sj.message_id
               WHERE sj.owner_id = ? ORDER BY sj.created_at DESC""",
            (owner_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_all_scheduled_jobs():
    """Bot qayta ishga tushganda barcha rejalarni tiklash uchun."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM scheduled_jobs")
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def delete_scheduled_job(owner_id: int, job_row_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT apscheduler_job_id FROM scheduled_jobs WHERE id = ? AND owner_id = ?",
            (job_row_id, owner_id),
        )
        row = await cursor.fetchone()
        await db.execute(
            "DELETE FROM scheduled_jobs WHERE id = ? AND owner_id = ?",
            (job_row_id, owner_id),
        )
        await db.commit()
        return dict(row) if row else None
