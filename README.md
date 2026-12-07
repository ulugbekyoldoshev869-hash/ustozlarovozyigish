# O'qituvchilarga ovoz yig'ish Telegram boti

O'quvchilar botining nusxasi, o'qituvchilar uchun moslangan. Python (aiogram 3) + PostgreSQL (yoki SQLite).
Ovozlar Railway Postgres bazasida saqlanadi, yangilashda o'chmaydi.

## Bot qanday ishlaydi
1. /start → majburiy kanallarga obuna → menyu: 🗳 Ovoz berish, 📊 Umumiy natijalar, 🏆 Top natijalar, ⏳ Qolgan vaqt.
2. Ovoz berish: Bo'lim tanlanadi: **Filial menejerlari, Operatorlar, Soha menejerlari, Mobilograflar, Ustozlar**.
   - Ustozlar: Fan → ustozlar ro'yxati → karta → ✅ Tasdiqlash.
   - Boshqa bo'limlar: darhol shu bo'lim xodimlari ro'yxati → karta → ✅ Tasdiqlash.
   Menyuda faqat nomzodi bor bo'limlar ko'rinadi.
3. Bitta foydalanuvchi har bir bo'limda bitta ovoz beradi (Ustozlarda: har bir fandan bitta).
4. `VOTING_DEADLINE` dan keyin ovoz berish yopiladi, natijalar ko'rinib turadi.

## Admin buyruqlari
`/result` (har bir fandan 1-2-3 o'rin, Excel), `/resultall` (hamma o'qituvchilar, Excel), `/restart` (ovozlarni 0 dan boshlash, tasdiq bilan, avval zaxira nusxa olinadi), `/stats`, `/students` (ro'yxat ID lari bilan), `/add Ism Familiya | Filial | Bo'lim` (ustoz uchun `/add Ism | Filial | Ustozlar | Fan`), `/del ID`, rasm + izoh `/photo ID`, `/template`, Excel faylni botga yuborish (qo'shish/yangilash).

## O'qituvchilar ro'yxati
`oqituvchilar.xlsx` (ustunlar: Ism familiya, Filial, Bo'lim, Fan, Rasm; Bo'lim bo'sh bo'lsa Ustozlar deb olinadi) va `photos/` papkasi. Baza bo'sh bo'lsa, bot birinchi ishga tushganda ularni o'zi yuklaydi.

## Railway'ga joylash
O'quvchilar boti bilan bir xil, faqat **alohida** GitHub repo va **alohida** Railway servis bo'lishi kerak:
1. @BotFather da **yangi bot** yarating (o'quvchilar botining tokenini ishlatmang).
2. Shu papkani yangi GitHub repo'ga push qiling (`git init`, `git add .`, `git commit -m "..."`, `git branch -M main`, `git remote add origin ...`, `git push -u origin main`).
3. Railway → New Project → Deploy from GitHub repo → yangi repo.
4. Variables: `BOT_TOKEN`, `ADMIN_IDS`, `CHANNELS=@alaziz_academy,@abdulaziz_avazovichY`, `VOTING_DEADLINE=2026-12-20 23:59`, `TIMEZONE=Asia/Tashkent`.
5. **Ma'lumotlar bazasi: PostgreSQL (tavsiya).** Railway loyihasida **+ New → Database → Add PostgreSQL** bosing. Keyin bot servisining **Variables** bo'limiga `DATABASE_URL=${{Postgres.DATABASE_URL}}` qo'shing. Ovozlar, foydalanuvchilar va nomzodlar Postgres'da saqlanadi: kodni yangilasangiz, botni qayta ishga tushirsangiz yoki qayta deploy qilsangiz ham o'chmaydi. Agar bot avval Volume (SQLite) bilan ishlagan bo'lsa, birinchi Postgres deployida Volume'ni uzmang: bot eski bazadagi hamma ovozlarni Postgres'ga o'zi ko'chiradi (loglarda «SQLite'dan PostgreSQL'ga ko'chirildi» chiqadi). Shundan keyin Volume shart emas. Postgres o'rniga Volume (`/bot/data`) ham ishlaydi.
6. Yangi botni ikkala kanalga admin qiling.
