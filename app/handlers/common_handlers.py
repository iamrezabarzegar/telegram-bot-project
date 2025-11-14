from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import crud
from app.keyboards import builders

common_router = Router()


@common_router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext):
    """
    هندلر دستور /start.
    بررسی می‌کند که کاربر ادمین است یا عادی.
    """
    await state.clear()
    user = message.from_user

    if user.id in settings.admin_ids_set:
        await message.answer(
            "به **پنل ادمین** خوش آمدید.",
            parse_mode="Markdown",
            reply_markup=builders.get_admin_keyboard()
        )
    else:
        await crud.get_or_create_user(session, user.id)
        await message.answer(
            "به ربات خوش آمدید!",
            reply_markup=builders.get_user_keyboard()
        )

@common_router.message(F.text == "⬅️ بازگشت به پنل ادمین")
async def admin_back_to_menu(message: Message, state: FSMContext):
    """
    دکمه بازگشت مخصوص ادمین برای پاک کردن state.
    """
    if message.from_user.id in settings.admin_ids_set:
        await state.clear()
        await message.answer(
            "در حال بازگشت به منوی اصلی ادمین.",
            reply_markup=builders.get_admin_keyboard()
        )
    else:
        await state.clear()


@common_router.message(F.text == "✅ اتمام افزودن اعضا")
async def user_done_adding(message: Message, state: FSMContext):
    """
    دکمه "اتمام" مخصوص کاربر برای خروج از state ایجاد گروه.
    """
    await state.clear()
    await message.answer(
        "خروج از حالت ایجاد گروه. می‌توانید گروه خود را از بخش «نمایش اطلاعات گروه من» مدیریت کنید.",
        reply_markup=builders.get_user_keyboard()
    )