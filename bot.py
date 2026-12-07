import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

import os

from app import admin, config, db, excel, user
from app.subscription import SubscriptionMiddleware


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands([BotCommand(command="start", description="Botni ishga tushirish")],
                              scope=BotCommandScopeDefault())
    admin_cmds = [
        BotCommand(command="start", description="Botni ishga tushirish"),
        BotCommand(command="admin", description="Admin yordam"),
        BotCommand(command="result", description="Top 3 natijalar (Excel)"),
        BotCommand(command="resultall", description="Barcha natijalar (Excel)"),
        BotCommand(command="stats", description="Statistika"),
        BotCommand(command="students", description="O'qituvchilar ro'yxati"),
        BotCommand(command="template", description="Excel namunasi"),
        BotCommand(command="restart", description="Ovozlarni 0 dan boshlash"),
    ]
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.set_my_commands(admin_cmds, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception as e:  # admin botga hali /start bosmagan bo'lishi mumkin
            logging.warning("Admin %s uchun buyruqlar o'rnatilmadi: %s", admin_id, e)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not config.BOT_TOKEN:
        raise SystemExit("BOT_TOKEN .env faylida ko'rsatilmagan")
    if not config.CHANNELS:
        logging.warning("CHANNELS ko'rsatilmagan — obuna tekshiruvi o'chiq")
    db.init()
    if db.stats()["students"] == 0 and config.SEED_FILE and os.path.isfile(config.SEED_FILE):
        with open(config.SEED_FILE, "rb") as f:
            added, _, errors = excel.import_students(f.read())
        logging.info("%s dan %s ta o'qituvchi yuklandi (xatolar: %s)", config.SEED_FILE, added, len(errors))

    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.message.outer_middleware(SubscriptionMiddleware())
    dp.callback_query.outer_middleware(SubscriptionMiddleware())
    dp.include_routers(admin.router, user.router)

    await set_commands(bot)
    if config.ON_RAILWAY and not config.HAS_VOLUME and not config.DATABASE_URL:
        warn = ("⚠️ Railway'da na PostgreSQL, na Volume ulangan! Har bir yangilashda ovozlar o'chib ketadi.\n"
                "Railway → servis → Settings → Volumes → mount path: /bot/data")
        logging.error(warn)
        for admin_id in config.ADMIN_IDS:
            try:
                await bot.send_message(admin_id, warn)
            except Exception:
                pass
    logging.info("Bot ishga tushdi. Ovoz berish tugash vaqti: %s", config.deadline_text())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
