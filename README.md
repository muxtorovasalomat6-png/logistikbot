# LogiBroadcast Bot

Logistika kanallariga bir vaqtda (yoki rejalashtirilgan holda) xabar yuborish uchun Telegram bot.

## Imkoniyatlari
- ➕ Kanal qo'shish / ➖ Kanal chiqarish
- 📝 Xabar qo'shish (bir nechta xabar saqlash mumkin)
- 🚀 Hozir barcha kanallarga yuborish
- ⏰ Belgilangan sana/vaqtda bir martalik yuborish
- 🔁 Har X daqiqada takrorlanuvchi yuborish
- 🗓 Rejalarni ko'rish va bekor qilish

## 1. Botni yaratish (BotFather)
1. Telegram'da @BotFather ga yozing
2. `/newbot` yuboring, nom va username bering
3. Sizga beriladigan **TOKEN**ni saqlab qo'ying (masalan `123456:AAExample...`)

## 2. O'z Telegram ID'ingizni bilib olish
@userinfobot ga yozing — u sizga ID raqamingizni beradi. Bu botdan faqat siz foydalanishingiz uchun kerak.

## 3. Lokal ishga tushirish (ixtiyoriy, test uchun)
```bash
pip install -r requirements.txt
cp .env.example .env
# .env faylini oching va BOT_TOKEN, ALLOWED_USER_IDS qiymatlarini kiriting
python bot.py
```

## 4. GitHub'ga yuklash
```bash
git init
git add .
git commit -m "LogiBroadcast bot"
git branch -M main
git remote add origin https://github.com/<username>/<repo-nomi>.git
git push -u origin main
```
> Diqqat: `.env` fayli `.gitignore` orqali GitHub'ga yuklanmaydi — bu to'g'ri, chunki u maxfiy TOKEN'ni o'z ichiga oladi.

## 5. Railway'da deploy qilish
1. https://railway.app ga kiring, **New Project → Deploy from GitHub repo** tanlang
2. Repo'ni tanlang (GitHub'ga ulanish so'ralsa, ruxsat bering)
3. Railway loyihani avtomatik aniqlaydi (Nixpacks, `Procfile`/`railway.json` orqali)
4. **Variables** bo'limiga o'ting va quyidagilarni qo'shing:
   - `BOT_TOKEN` = BotFather'dan olingan token
   - `ALLOWED_USER_IDS` = sizning Telegram ID'ingiz (bir nechta bo'lsa vergul bilan: `111,222`)
5. **Deploy** tugmasini bosing. Loglarda `Bot ishga tushdi.` degan xabarni ko'rsangiz — tayyor.

> Eslatma: bu bot **worker** (fon jarayoni) sifatida ishlaydi — u tashqi HTTP so'rovlarini kutmaydi, Telegram serverlariga o'zi ulanib turadi (polling). Shuning uchun Railway'da domain/port sozlash shart emas.

## 6. Foydalanish
1. Botni Telegram'da toping va `/start` bosing
2. Har bir kanalingizga botni **admin** qilib qo'shing (xabar yuborish huquqi bilan)
3. "➕ Kanal qo'shish" tugmasini bosib, kanaldan bir xabarni bot'ga forward qiling
4. "📝 Xabar qo'shish" orqali yubormoqchi bo'lgan matnni kiriting
5. "📨 Xabarlarim" dan xabarni tanlab: hozir yuboring, bir martalik vaqt belgilang yoki takrorlanuvchi qiling

## Muhim eslatmalar
- Bot **kanalning o'zidan** (bot nomidan) xabar yuboradi — bu Telegram qoidalariga to'liq mos, xavfsiz yo'l.
- Shaxsiy akkountdan avtomatik ko'plab guruhga xabar yuborish (userbot) Telegram tomonidan spam sifatida aniqlanib, akkount bloklanishiga olib kelishi mumkin — shuning uchun bu loyihada ishlatilmadi.
- Ma'lumotlar SQLite faylida (`bot.db`) saqlanadi. Railway'da konteyner qayta ishga tushganda fayl tizimi standart holatda saqlanmasligi mumkin — doimiy saqlash kerak bo'lsa, Railway'da **Volume** qo'shib, `DB_PATH` ni shu volume ichiga ko'rsating.
