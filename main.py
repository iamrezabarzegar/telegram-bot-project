import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

# --- ایمپورت‌های جدید ---
from aiogram.types import BotCommand
from aiogram.client.bot import DefaultBotProperties
# --- پایان ایمپورت‌های جدید ---

from app.config import settings
from app.db.engine import init_db, get_session, async_session_factory
from app.handlers import common_handlers, admin_handlers, user_handlers
from app.middleware.db_middleware import DbSessionMiddleware
from app.middleware.throttling_middleware import ThrottlingMiddleware

# راه‌اندازی لاگ‌گیری
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def set_main_menu(bot: Bot):
    """
    منوی دستورات اصلی (دکمه "Menu" در چت) را تنظیم می‌کند.
    این به عنوان یک "دکمه فرار" عمل می‌کند.
    """
    main_menu_commands = [
        BotCommand(
            command="/start",
            description="شروع مجدد ربات / بازگشت به منوی اصلی"
        )
    ]

    # تنظیم دستورات برای همه کاربران
    await bot.set_my_commands(main_menu_commands)


async def main():
    """
    نقطه ورود اصلی ربات.
    """
    logger.info("در حال اجرای ربات...")

    await init_db()
    logger.info("پایگاه داده راه‌اندازی شد.")

    # --- بهینه‌سازی: تنظیم Markdown به عنوان پیش‌فرض ---
    default_props = DefaultBotProperties(parse_mode="Markdown")
    bot = Bot(token=settings.bot_token, default=default_props)
    # --- پایان بهینه‌سازی ---

    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # --- ثبت Middleware ---
    # میدل‌ور دیتابیس (برای هر آپدیت یک session ایجاد می‌کند)
    dp.update.middleware(DbSessionMiddleware(session_pool=async_session_factory))

    # میدل‌ور محدودکننده نرخ (جلوگیری از اسپم)
    dp.message.middleware(ThrottlingMiddleware())

    # --- ثبت روترها ---
    logger.info("در حال ثبت روترها...")

    dp.include_router(common_handlers.common_router)
    dp.include_router(admin_handlers.admin_router)
    dp.include_router(user_handlers.user_router)

    # --- شروع Polling ---
    logger.info("در حال شروع Polling...")
    try:
        # حذف آپدیت‌های در صف مانده (زمانی که ربات آفلاین بوده)
        await bot.delete_webhook(drop_pending_updates=True)

        # --- دستور جدید: تنظیم منوی اصلی (/start) ---
        await set_main_menu(bot)

        # شروع دریافت آپدیت‌ها
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"خطا در هنگام Polling: {e}", exc_info=True)
    finally:
        logger.info("ربات در حال خاموش شدن است.")
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("اجرای ربات توسط کاربر متوقف شد.")