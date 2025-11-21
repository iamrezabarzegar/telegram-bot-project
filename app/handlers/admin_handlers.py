import asyncio
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from app.config import settings
from app.db import crud
from app.keyboards import builders, inline
from app.states.states import AdminPanel

admin_router = Router()

admin_router.message.filter(F.from_user.id.in_(settings.admin_ids_set))
admin_router.callback_query.filter(F.from_user.id.in_(settings.admin_ids_set))


# --- 1. انتخاب دانشجو و مدیریت امتیاز ---

@admin_router.message(F.text == "انتخاب دانشجو")
async def admin_select_user_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(AdminPanel.SelectUser)
    await message.answer(
        "لطفا شماره دانشجویی کاربر را وارد کنید:",
        reply_markup=builders.get_admin_cancel_keyboard()
    )


@admin_router.message(AdminPanel.SelectUser)
async def admin_student_id_entered(message: Message, state: FSMContext, session: AsyncSession):
    student_id = message.text.strip()

    user = await crud.get_user_by_student_id(session, student_id)

    if user:
        score = await crud.get_user_total_score(session, user.telegram_id)

        await state.update_data(target_user_id=user.telegram_id, student_id=user.student_id)
        await state.set_state(AdminPanel.UserSelected)

        await message.answer(
            f"✅ کاربر پیدا شد.\n"
            f"شماره دانشجویی: `{user.student_id}`\n"
            f"امتیاز کل: **{score}**\n\n"
            f"چه کاری می‌خواهید انجام دهید؟",
            parse_mode="Markdown",
            reply_markup=builders.get_admin_user_selected_keyboard()
        )
    else:
        await message.answer(
            "⚠️ کاربری با این شماره دانشجویی یافت نشد.\n"
            "لطفا مجدد تلاش کنید.",
            reply_markup=builders.get_admin_cancel_keyboard()
        )


@admin_router.message(AdminPanel.UserSelected, F.text == "افزایش امتیاز")
async def admin_increase_score(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.set_state(AdminPanel.IncreaseScore)
    await message.answer(
        f"مقدار امتیازی که می‌خواهید به کاربر `{data['student_id']}` **اضافه** کنید را وارد نمایید:",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_score_entry_keyboard()
    )


@admin_router.message(AdminPanel.UserSelected, F.text == "کاهش امتیاز")
async def admin_decrease_score(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.set_state(AdminPanel.DecreaseScore)
    await message.answer(
        f"مقدار امتیازی که می‌خواهید از کاربر `{data['student_id']}` **کسر** کنید را وارد نمایید:",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_score_entry_keyboard()
    )


@admin_router.message(F.text == "⬅️ بازگشت به منوی دانشجو")
async def admin_back_to_user_menu(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    target_user_id = data.get('target_user_id')

    if not target_user_id:
        await state.clear()
        await message.answer("در حال بازگشت به منوی اصلی ادمین.", reply_markup=builders.get_admin_keyboard())
        return

    score = await crud.get_user_total_score(session, target_user_id)
    await state.set_state(AdminPanel.UserSelected)
    await message.answer(
        f"کاربر: `{data['student_id']}` (امتیاز: {score})\nچه کاری می‌خواهید انجام دهید؟",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_user_selected_keyboard()
    )


@admin_router.message(AdminPanel.IncreaseScore)
async def admin_increase_value_entered(message: Message, state: FSMContext, session: AsyncSession):
    try:
        score_change = int(message.text)
    except ValueError:
        await message.answer(
            "ورودی نامعتبر است. لطفاً یک عدد صحیح وارد کنید.",
            reply_markup=builders.get_admin_score_entry_keyboard()
        )
        return

    data = await state.get_data()
    target_user_id = data['target_user_id']
    admin_id = message.from_user.id

    await crud.modify_user_score(session, target_user_id, admin_id, score_change)

    new_score = await crud.get_user_total_score(session, target_user_id)

    await state.set_state(AdminPanel.UserSelected)
    await message.answer(
        f"✅ امتیاز ثبت شد.\nامتیاز جدید کاربر: **{new_score}**",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_user_selected_keyboard()
    )


@admin_router.message(AdminPanel.DecreaseScore)
async def admin_decrease_value_entered(message: Message, state: FSMContext, session: AsyncSession):
    try:
        score_change = int(message.text)
        if score_change > 0:
            score_change = -score_change
    except ValueError:
        await message.answer(
            "ورودی نامعتبر است. لطفاً یک عدد صحیح وارد کنید.",
            reply_markup=builders.get_admin_score_entry_keyboard()
        )
        return

    data = await state.get_data()
    target_user_id = data['target_user_id']
    admin_id = message.from_user.id

    await crud.modify_user_score(session, target_user_id, admin_id, score_change)

    new_score = await crud.get_user_total_score(session, target_user_id)

    await state.set_state(AdminPanel.UserSelected)
    await message.answer(
        f"✅ امتیاز ثبت شد.\nامتیاز جدید کاربر: **{new_score}**",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_user_selected_keyboard()
    )


# --- NEW FEATURE: ایجاد عضو جدید (Admin Create User) ---

@admin_router.message(F.text == "ایجاد عضو جدید")
async def admin_create_member_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(AdminPanel.AddMember)
    await message.answer(
        "لطفاً **شماره دانشجویی** کاربر جدید را وارد کنید.\n\n"
        "این کاربر در یک گروه موقت ۳ رقمی ایجاد خواهد شد.",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_cancel_keyboard()
    )


@admin_router.message(AdminPanel.AddMember)
async def admin_create_member_perform(message: Message, state: FSMContext, session: AsyncSession):
    student_id = message.text.strip()
    if not student_id:
        await message.answer("شماره دانشجویی نمی‌تواند خالی باشد.")
        return

    # Check if user already exists
    existing = await crud.get_user_by_student_id(session, student_id)
    if existing:
        await message.answer(
            f"⚠️ کاربری با شماره دانشجویی `{student_id}` قبلاً وجود دارد.",
            parse_mode="Markdown",
            reply_markup=builders.get_admin_keyboard()
        )
        await state.clear()
        return

    # Create the placeholder user
    user = await crud.create_admin_placeholder_user(session, student_id)

    # Get their group code (it's a new random one)
    group = await crud.get_active_group_for_user(session, user.telegram_id)

    await message.answer(
        f"✅ کاربر جدید با موفقیت ایجاد شد.\n\n"
        f"شماره دانشجویی: `{user.student_id}`\n"
        f"کد گروه موقت: `{group.group_code}`\n\n"
        "هنگامی که این کاربر ربات را استارت بزند و شماره دانشجویی خود را وارد کند، اطلاعاتش به حساب واقعی او منتقل خواهد شد.",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_keyboard()
    )
    await state.clear()


# --- 2. آپلود خبر (بدون تغییر) ---

@admin_router.message(F.text == "آپلود خبر")
async def admin_upload_news(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(AdminPanel.UploadNews)
    await message.answer(
        "لطفاً محتوای خبر را ارسال کنید.\n\n"
        "می‌توانید ارسال کنید:\n"
        "- یک **عکس** (با یا بدون کپشن)\n"
        "- فقط **متن**",
        parse_mode="Markdown",
        reply_markup=builders.get_admin_cancel_keyboard()
    )


@admin_router.message(AdminPanel.UploadNews, (F.text | F.photo))
async def admin_news_content_received(message: Message, state: FSMContext):
    file_id = None
    caption = None

    if message.photo:
        file_id = message.photo[-1].file_id
        caption = message.caption
    elif message.text:
        caption = message.text

    if file_id is None and caption is None:
        await message.answer(
            "خطا: امکان پردازش محتوا وجود ندارد. لطفاً دوباره تلاش کنید.",
            reply_markup=builders.get_admin_cancel_keyboard()
        )
        return

    await state.update_data(file_id=file_id, caption=caption)
    await state.set_state(AdminPanel.UploadNewsConfirm)

    await message.answer("--- پیش‌نمایش ---")
    if file_id:
        await message.answer_photo(
            photo=file_id,
            caption=caption,
            parse_mode="Markdown"
        )
    else:
        await message.answer(
            caption,
            parse_mode="Markdown"
        )

    await message.answer(
        "آیا مطمئن هستید که می‌خواهید این مورد را به عنوان آخرین خبر تنظیم و برای **تمام کاربران** ارسال کنید؟",
        reply_markup=inline.get_news_confirm_keyboard()
    )


@admin_router.message(AdminPanel.UploadNews)
async def admin_news_wrong_content(message: Message, state: FSMContext):
    await message.answer(
        "محتوای نامعتبر. لطفاً یک پیام متنی یا یک عکس ارسال کنید.",
        reply_markup=builders.get_admin_cancel_keyboard()
    )


@admin_router.callback_query(AdminPanel.UploadNewsConfirm, F.data.startswith("news_confirm:"))
async def admin_news_confirm_callback(cb: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot):
    await cb.answer()
    action = cb.data.split(":")[-1]

    if action == "yes":
        data = await state.get_data()
        file_id = data.get('file_id')
        caption = data.get('caption')

        await crud.set_latest_news(
            session=session,
            file_id=file_id,
            caption=caption
        )

        await cb.message.edit_text("✅ **خبر منتشر شد!**\n\nدر حال ارسال برای تمام کاربران...")

        all_users = await crud.get_all_users(session)
        broadcast_count = 0
        fail_count = 0

        for user in all_users:
            # Skip placeholder users (negative IDs)
            if user.telegram_id < 0:
                continue

            try:
                if file_id:
                    await bot.send_photo(
                        chat_id=user.telegram_id,
                        photo=file_id,
                        caption=caption,
                        parse_mode="Markdown"
                    )
                elif caption:
                    await bot.send_message(
                        chat_id=user.telegram_id,
                        text=caption,
                        parse_mode="Markdown"
                    )
                broadcast_count += 1
            except (TelegramBadRequest, TelegramForbiddenError):
                fail_count += 1
            await asyncio.sleep(0.05)

        await cb.message.answer(
            f"**ارسال همگانی تکمیل شد!**\n"
            f"ارسال موفق: {broadcast_count} کاربر\n"
            f"ارسال ناموفق (ربات بلاک شده): {fail_count} کاربر",
            reply_markup=builders.get_admin_keyboard()
        )

    else:
        await cb.message.edit_text("❌ **لغو شد.**\n\nارسال خبر لغو گردید.")
        await cb.message.answer("در حال بازگشت به منوی ادمین.", reply_markup=builders.get_admin_keyboard())

    await state.clear()


# --- 3. نمایش اطلاعات تمام گروه‌ها ---

@admin_router.message(F.text == "نمایش اطلاعات تمام گروه‌ها")
async def admin_show_all_groups(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    all_groups_data = await crud.get_all_groups_info(session)

    if not all_groups_data:
        await message.answer("هنوز هیچ گروهی در پایگاه داده وجود ندارد.")
        return

    response_text = "--- 👥 **اطلاعات تمام گروه‌ها** 👥 ---\n\n"

    for item in all_groups_data:
        group = item['group']
        score = item['score']
        members = item['members']

        response_text += f"🔵 **کد گروه:** `{group.group_code}`\n"
        response_text += f"   **امتیاز کل:** {score}\n"
        response_text += f"   **اعضا ({len(members)}):**\n"

        if not members:
            response_text += "      - *هیچ عضوی یافت نشد*\n"
            continue

        for member_link in members:
            user = member_link.user
            status = member_link.status.value if member_link.status else 'N/A'

            tg_id_display = str(user.telegram_id)
            if user.telegram_id < 0:
                tg_id_display = "خالی (ایجاد شده توسط ادمین)"

            response_text += (
                f"      - **{user.student_id}** "
                f"(TG: `{tg_id_display}`, "
                f"وضعیت: `{status}`)\n"
            )
        response_text += "--------------------\n"

    if len(response_text) > 4096:
        await message.answer("حجم اطلاعات زیاد است، در چند بخش ارسال می‌شود...")
        for i in range(0, len(response_text), 4096):
            await message.answer(
                response_text[i:i + 4096],
                parse_mode="Markdown"
            )
    else:
        await message.answer(
            response_text,
            parse_mode="Markdown"
        )