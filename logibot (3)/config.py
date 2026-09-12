import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

_allowed_raw = os.getenv("ALLOWED_USER_IDS", "")
ALLOWED_USER_IDS = {
    int(x.strip()) for x in _allowed_raw.split(",") if x.strip().isdigit()
}

DB_PATH = os.getenv("DB_PATH", "bot.db")

# Userbot (shaxsiy akkountlar orqali yuborish) uchun my.telegram.org'dan olingan kalitlar
API_ID = int(os.getenv("TELEGRAM_API_ID", "0") or "0")
API_HASH = os.getenv("TELEGRAM_API_HASH", "")

MAX_ACCOUNT_SLOTS = 10


def is_allowed(user_id: int) -> bool:
    # Agar ALLOWED_USER_IDS bo'sh bo'lsa - hammaga ruxsat (tavsiya etilmaydi)
    if not ALLOWED_USER_IDS:
        return True
    return user_id in ALLOWED_USER_IDS
