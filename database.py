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
    method TEXT DEFAULT 'bot',    -- 'bot' yoki 'userbot'
    account_slot INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS userbot_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    slot INTEGER NOT NULL,
    phone TEXT,
    session_string TEXT,
    display_name TEXT,
    connected_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(owner_id, slot)
);

CREATE TABLE IF NOT EXISTS ub_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    slot INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    title TEXT,
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(owner_id, slot, chat_id)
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
                             interval_minutes=None, apscheduler_job_id=None,
                             method="bot", account_slot=1):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """INSERT INTO scheduled_jobs
               (owner_id, message_id, job_type, run_at, interval_minutes, apscheduler_job_id, method, account_slot)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (owner_id, message_id, job_type, run_at, interval_minutes, apscheduler_job_id, method, account_slot),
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


# ---------- USERBOT ACCOUNTS ----------

async def save_account(owner_id: int, slot: int, phone: str, session_string: str, display_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO userbot_accounts (owner_id, slot, phone, session_string, display_name)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(owner_id, slot) DO UPDATE SET
                 phone=excluded.phone,
                 session_string=excluded.session_string,
                 display_name=excluded.display_name,
                 connected_at=CURRENT_TIMESTAMP""",
            (owner_id, slot, phone, session_string, display_name),
        )
        await db.commit()


async def get_accounts(owner_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM userbot_accounts WHERE owner_id = ? ORDER BY slot",
            (owner_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_account(owner_id: int, slot: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM userbot_accounts WHERE owner_id = ? AND slot = ?",
            (owner_id, slot),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_all_accounts():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM userbot_accounts")
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def remove_account(owner_id: int, slot: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM userbot_accounts WHERE owner_id = ? AND slot = ?",
            (owner_id, slot),
        )
        await db.execute(
            "DELETE FROM ub_channels WHERE owner_id = ? AND slot = ?",
            (owner_id, slot),
        )
        await db.commit()


# ---------- USERBOT CHANNELS (guruhlar) ----------

async def add_ub_channel(owner_id: int, slot: int, chat_id: int, title: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO ub_channels (owner_id, slot, chat_id, title) VALUES (?, ?, ?, ?)",
            (owner_id, slot, chat_id, title),
        )
        await db.commit()


async def remove_ub_channel(owner_id: int, row_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM ub_channels WHERE id = ? AND owner_id = ?",
            (row_id, owner_id),
        )
        await db.commit()


async def get_ub_channels(owner_id: int, slot: int = None):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if slot is not None:
            cursor = await db.execute(
                "SELECT * FROM ub_channels WHERE owner_id = ? AND slot = ? ORDER BY added_at DESC",
                (owner_id, slot),
            )
        else:
            cursor = await db.execute(
                "SELECT * FROM ub_channels WHERE owner_id = ? ORDER BY slot, added_at DESC",
                (owner_id,),
            )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def is_ub_channel_saved(owner_id: int, slot: int, chat_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM ub_channels WHERE owner_id = ? AND slot = ? AND chat_id = ?",
            (owner_id, slot, chat_id),
        )
        row = await cursor.fetchone()
        return row is not None


async def toggle_ub_channel(owner_id: int, slot: int, chat_id: int, title: str) -> bool:
    """Qo'shadi yoki o'chiradi. True qaytarsa - qo'shildi, False - o'chirildi."""
    exists = await is_ub_channel_saved(owner_id, slot, chat_id)
    if exists:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM ub_channels WHERE owner_id = ? AND slot = ? AND chat_id = ?",
                (owner_id, slot, chat_id),
            )
            await db.commit()
        return False
    else:
        await add_ub_channel(owner_id, slot, chat_id, title)
        return True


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
