"""
Bu skriptni O'Z KOMPYUTERINGIZDA ishga tushiring (Railway serverida emas).
U sizning Telegram akkauntingizga kiradi va "session string" ni chiqaradi -
shu matnni botga "Session orqali ulash" tugmasi orqali kiritasiz.

O'RNATISH:
    pip install telethon

ISHGA TUSHIRISH:
    python generate_session.py

Kerak bo'ladigan narsalar: API_ID va API_HASH (my.telegram.org'dan),
va akkauntning telefon raqami + unga keladigan kod (va agar bo'lsa 2FA parol).

DIQQAT: chiqadigan session string - bu akkauntingizga to'liq kirish huquqi
demakdir. Uni hech kimga, hech qayerga (jamoat chatlariga, GitHub'ga) yubormang -
faqat to'g'ridan-to'g'ri botga joylang.
"""
from telethon import TelegramClient
from telethon.sessions import StringSession

# --- SHU IKKI QIYMATNI O'ZGARTIRING (Railway'da ishlatgan bilan bir xil bo'lsin) ---
API_ID = 39763224
API_HASH = "cd7be812098d896334ec7bdcc7f23d04"
# ------------------------------------------------------------------------------

with TelegramClient(StringSession(), API_ID, API_HASH) as client:
    session_string = client.session.save()
    print("\n" + "=" * 60)
    print("TAYYOR! Quyidagi matnni nusxalab, botga joylang:")
    print("=" * 60)
    print(session_string)
    print("=" * 60)
