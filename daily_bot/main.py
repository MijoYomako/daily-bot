import asyncio
import logging
import sys

from dotenv import load_dotenv

load_dotenv()

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from daily_bot.config import MSK, load_settings
from daily_bot.handlers import morning as morning_handler
from daily_bot.handlers import note as note_handler
from daily_bot.handlers import plan as plan_handler
from daily_bot.handlers import start as start_handler
from daily_bot.handlers.morning import send_morning_message
from daily_bot.middleware import WhitelistMiddleware
from daily_bot.services.digest import send_weekly_digest
from daily_bot.services.notion import NotionService
from daily_bot.storage import StateStore

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("daily_bot")


async def main() -> None:
    settings = load_settings()
    bot = Bot(token=settings.bot_token)
    notion = NotionService(settings)

    me = await bot.get_me()
    log.info("Telegram OK: @%s", me.username)
    await notion.verify_connection()
    log.info("Notion OK")

    dp = Dispatcher(storage=MemoryStorage())
    whitelist = WhitelistMiddleware(settings.user_chat_id)
    dp.message.outer_middleware(whitelist)
    dp.callback_query.outer_middleware(whitelist)

    dp.include_router(start_handler.router)
    dp.include_router(note_handler.router)
    dp.include_router(plan_handler.router)
    dp.include_router(morning_handler.router)

    dp["notion"] = notion
    dp["settings"] = settings
    dp["bot"] = bot

    state_store = StateStore(settings.state_path)

    async def morning_job() -> None:
        if state_store.was_morning_sent_today():
            log.info("Morning already sent today, skipping")
            return
        log.info("Triggering morning flow")
        await send_morning_message(bot, notion, settings, dp.fsm.storage)
        state_store.mark_morning_sent_today()

    async def digest_job() -> None:
        log.info("Triggering weekly digest")
        await send_weekly_digest(bot, notion, settings, state_store)

    scheduler = AsyncIOScheduler(timezone=MSK)
    scheduler.add_job(morning_job, "cron", hour=9, minute=0)
    scheduler.add_job(digest_job, "cron", day_of_week="sun", hour=21, minute=0)
    scheduler.start()
    log.info("Scheduler started")

    log.info("Starting polling")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
