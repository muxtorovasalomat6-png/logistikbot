# LogiBroadcast Bot

Logistika guruhlariga sizning shaxsiy Telegram akkauntlaringiz orqali (1-3 ta akkaunt) bir vaqtda
yoki rejalashtirilgan holda xabar yuborish uchun boshqaruv boti.

## Imkoniyatlari
- 🔑 1-3 ta shaxsiy akkaunt ulash (telefon + SMS kod orqali)
- ➕ Har bir akkaunt a'zo bo'lgan guruhlar ro'yxatidan kerakliларini belgilash
- ➖ Tanlangan guruhlarni ro'yxatdan chiqarish
- 📝 Xabar qo'shish (bir nechta xabar saqlash mumkin)
- 🚀 Hozir barcha tanlangan guruhlarga (tanlangan akkaunt orqali) yuborish
- ⏰ Belgilangan sana/vaqtda bir martalik yuborish
- 🔁 Har X daqiqada takrorlanuvchi yuborish
- 🗓 Rejalarni ko'rish va bekor qilish

## ⚠️ Muhim xavfsizlik eslatmasi
Bu bot sizning shaxsiy Telegram akkauntlaringizdan avtomatik xabar yuboradi (userbot).
Bu rasmiy Telegram Bot API emas, balki shaxsiy akkaunt sessiyasi orqali ishlaydi — Telegram
buni tez-tez va ko'p miqdorda ishlatilganda spam sifatida aniqlab, akkauntni cheklashi yoki
bloklashi mumkin. Xavfni kamaytirish uchun:
- Guruhlarga yuborish oralig'ini kamida **30 daqiqa** qilib belgilang
- Bitta akkauntga judа ko'p (masalan 500+) guruh bog'lamang — kerak bo'lsa 2-3 akkauntga bo'lib tarqating
- Kod ichida xabarlar orasida avtomatik 3-8 soniyalik tasodifiy pauza qo'yilgan — bu ataylab qilingan, o'chirmang

## 1. Botni yaratish (BotFather)
1. Telegram'da @BotFather ga yozing
2. `/newbot` yuboring, nom va username bering
3. Sizga beriladigan **TOKEN**ni saqlab qo'ying (masalan `123456:AAExample...`)

## 2. O'z Telegram ID'ingizni bilib olish
@userinfobot ga yozing — u sizga ID raqamingizni beradi. Bu botdan faqat siz foydalanishingiz uchun kerak.

## 2.5. API_ID va API_HASH olish (userbot uchun majburiy)
1. https://my.telegram.org saytiga kiring, telefon raqamingiz bilan tasdiqlang
2. "API development tools" bo'limiga o'ting
3. Forma to'ldiring (App title, Short name, Platform: Other)
4. Sizga beriladigan **api_id** (raqam) va **api_hash** (harf-raqamli)ni saqlab qo'ying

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
   - `TELEGRAM_API_ID` = my.telegram.org'dan olingan api_id
   - `TELEGRAM_API_HASH` = my.telegram.org'dan olingan api_hash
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
