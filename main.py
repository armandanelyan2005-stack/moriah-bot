import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database import init_db, close_db
import handlers_user
import handlers_admin


async def main():
    logging.basicConfig(level=logging.INFO)

    if not BOT_TOKEN or BOT_TOKEN.startswith("PUT_") or len(BOT_TOKEN) < 30:
        print("❌ BOT_TOKEN-ը սխալ է կամ բացակայում է։")
        print("   Արա՝ export BOT_TOKEN='xxx:yyy'  կամ գրիր config.py-ում։")
        return

    await init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(handlers_admin.router)
    dp.include_router(handlers_user.router)

    print("🚀 Moriah — Christian Art բոտը գործարկվեց...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await close_db()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
