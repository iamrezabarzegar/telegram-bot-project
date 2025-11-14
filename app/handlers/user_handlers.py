import re
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram.exceptions import TelegramBadRequest

from app.db import crud
from app.keyboards import builders, inline
from app.states.states import UserPanel
from app.config import settings

user_router = Router()


def parse_user_details(text: str) -> dict:
    """
    متن ۴ خطی اطلاعات کاربر را پارس می‌کند.
    """
    lines = text.strip().split('\n')
    if len(lines) != 4:
        raise ValueError("اطلاعات ارسالی باید در چهار خط و زیر یکدیگر ارسال شوند.")

    student_id = lines[0].strip()
    telegram_id_str = lines[1].strip()
    name = lines[2].strip()
    family_name = lines[3].strip()

    if not (student_id and telegram_id_str and name and family_name):
        raise ValueError("اطلاعات تمام قسمت‌های مورد نیاز را پر کنید.")

    try:
        telegram_id = int(telegram_id_str)
    except ValueError:
        raise ValueError("آیدی تلگرام باید عددی باشد.")

    return {
        "student_id": student_id,
        "telegram_id": telegram_id,
        "name": name,
        "family_name": family_name
    }


@user_router.message(F.text == "⬅️ بازگشت به منوی اصلی")
async def user_back_to_menu(message: Message, state: FSMContext):
    """
    دکمه بازگشت مخصوص کاربر برای پاک کردن state و بازگشت به منوی اصلی.
    """
    await state.clear()
    await message.answer(
        "در حال بازگشت به منوی اصلی...",
        reply_markup=builders.get_user_keyboard()
    )


# --- 1. ایجاد گروه جدید ---

@user_router.message(F.text == "ایجاد گروه جدید")
async def user_create_group(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    existing_group = await crud.get_active_group_for_user(session, message.from_user.id)
    if existing_group:
        await message.answer(
            f"⚠️ شما در حال حاضر عضو گروه **{existing_group.group_code}** هستید.\nنمی‌توانید گروه جدیدی بسازید یا عضو گروه دیگری شوید.",
            parse_mode="Markdown"
        )
        return

    await state.set_state(UserPanel.CreateGroup_AwaitFirstMember)
    await message.answer(
        "در حال ایجاد گروه جدید...\n\n"
        "شما باید **خودتان** را به عنوان اولین عضو اضافه کنید.\n"
        "لطفاً اطلاعات خود را در **۴ خط** به فرمت زیر ارسال کنید:\n\n"
        "شماره دانشجویی\n"
        "آیدی عددی تلگرام\n"
        "نام\n"
        "نام خانوادگی\n\n"
        f"*(آیدی تلگرام شما: `{message.from_user.id}`)*",
        parse_mode="Markdown",
        reply_markup=builders.get_user_cancel_keyboard()
    )


@user_router.message(UserPanel.CreateGroup_AwaitFirstMember)
async def user_create_group_first_member(message: Message, state: FSMContext, session: AsyncSession):
    if message.text == "⬅️ بازگشت به منوی اصلی":
        await state.clear()
        await message.answer("ایجاد گروه لغو شد.", reply_markup=builders.get_user_keyboard())
        return

    try:
        details = parse_user_details(message.text)
    except ValueError as e:
        await message.answer(f"⚠️ **فرمت نامعتبر:** {e}\nلطفاً دوباره تلاش کنید.")
        return

    if details['telegram_id'] != message.from_user.id:
        await message.answer(
            f"⚠️ **آیدی تلگرام اشتباه است!**\n"
            f"شما باید ابتدا خودتان را اضافه کنید. آیدی تلگرام شما `{message.from_user.id}` است.\n"
            "لطفاً اطلاعات خود را دوباره ارسال کنید.",
            parse_mode="Markdown"
        )
        return

    try:
        new_group = await crud.create_new_group(
            session=session,
            creator_id=details['telegram_id'],
            student_id=details['student_id'],
            name=details['name'],
            family_name=details['family_name']
        )

        await state.set_state(UserPanel.CreateGroup_AwaitNewMember)
        await state.update_data(group_id=new_group.id)

        await message.answer(
            f"✅ **گروه ایجاد شد!**\n\n"
            f"کد گروه جدید شما: `{new_group.group_code}`\n"
            "کاربران دیگر می‌توانند با این کد عضو شوند.\n\n"
            "اکنون می‌توانید تا ۴ عضو دیگر را اضافه کنید. از دکمه‌های زیر استفاده کنید.",
            parse_mode="Markdown",
            reply_markup=builders.get_group_creation_keyboard()
        )

    except Exception as e:
        await message.answer(f"خطایی هنگام ایجاد گروه رخ داد: {e}")
        await state.clear()


@user_router.message(F.text == "اضافه کردن عضو جدید")
async def user_add_new_member_prompt(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state != UserPanel.CreateGroup_AwaitNewMember:
        await message.answer("این دکمه برای ایجاد گروه است. برای مدیریت گروه خود از «نمایش اطلاعات گروه من» استفاده کنید.",
                             reply_markup=builders.get_user_keyboard())
        return

    await message.answer(
        "لطفاً اطلاعات عضو جدید را در **۴ خط** ارسال کنید:\n\n"
        "شماره دانشجویی\n"
        "آیدی عددی تلگرام\n"
        "نام\n"
        "نام خانوادگی",
        parse_mode="Markdown",
        reply_markup=builders.get_group_creation_keyboard()
    )


@user_router.message(UserPanel.CreateGroup_AwaitNewMember, F.text)
async def user_create_group_add_member(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    try:
        details = parse_user_details(message.text)
    except ValueError as e:
        await message.answer(f"⚠️ **فرمت نامعتبر:** {e}\nلطفاً دوباره تلاش کنید.")
        return

    if details['telegram_id'] == message.from_user.id:
        await message.answer("شما قبلاً خودتان را اضافه کرده‌اید. برای افزودن دیگران از دکمه «اضافه کردن عضو جدید» استفاده کنید.")
        return

    existing_group = await crud.get_active_group_for_user(session, details['telegram_id'])
    if existing_group:
        await message.answer(
            f"⚠️ **کاربر در گروه دیگری است!**\n"
            f"{details['name']} (آیدی: {details['telegram_id']}) در حال حاضر عضو یک گروه دیگر است.\n"
            "امکان افزودن این کاربر وجود ندارد."
        )
        return

    data = await state.get_data()
    group_id = data['group_id']

    active_members = await crud.get_group_active_members(session, group_id)
    if len(active_members) >= 5:
        await message.answer("⚠️ **ظرفیت گروه تکمیل است!**\nشما در حال حاضر ۵ عضو فعال دارید.")
        await state.clear()
        await message.answer("در حال بازگشت به منوی اصلی.", reply_markup=builders.get_user_keyboard())
        return

    try:
        new_member = await crud.add_pending_member_to_group(
            session=session,
            group_id=group_id,
            tg_id=details['telegram_id'],
            student_id=details['student_id'],
            name=details['name'],
            family_name=details['family_name']
        )

        group = await session.get(crud.Group, group_id)

        await bot.send_message(
            chat_id=new_member.telegram_id,
            text=f"👋 سلام {new_member.name}!\n\n"
                 f"شما توسط {message.from_user.full_name} برای پیوستن به گروه **{group.group_code}** دعوت شده‌اید.\n\n"
                 "آیا دعوت را می‌پذیرید؟",
            parse_mode="Markdown",
            reply_markup=inline.get_group_invite_keyboard(group.id)
        )

        await message.answer(
            f"✅ **دعوت‌نامه ارسال شد!**\n"
            f"دعوت‌نامه برای {new_member.name} {new_member.family_name} ارسال شد.\n"
            "ایشان باید دعوت را برای پیوستن به گروه تایید کنند."
        )

    except TelegramBadRequest:
        await message.answer(
            f"⚠️ **امکان ارسال دعوت‌نامه وجود ندارد!**\n"
            f"ارسال پیام به {details['name']} (آیدی: {details['telegram_id']}) ناموفق بود.\n"
            "این معمولاً به این دلیل است که ایشان ربات را استارت نکرده یا آن را بلاک کرده‌اند."
        )
    except Exception as e:
        await message.answer(f"خطایی رخ داد: {e}")


# --- 2. عضویت در گروه ---

@user_router.message(F.text == "عضویت در گروه")
async def user_join_group(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    existing_group = await crud.get_active_group_for_user(session, message.from_user.id)
    if existing_group:
        await message.answer(
            f"⚠️ شما در حال حاضر عضو گروه **{existing_group.group_code}** هستید.\nنمی‌توانید عضو گروه دیگری شوید.",
            parse_mode="Markdown"
        )
        return

    await state.set_state(UserPanel.JoinGroup_AwaitCode)
    await message.answer(
        "لطفاً کد ۵ رقمی گروهی که می‌خواهید به آن بپیوندید را وارد کنید:",
        reply_markup=builders.get_user_cancel_keyboard()
    )


@user_router.message(UserPanel.JoinGroup_AwaitCode)
async def user_join_code_entered(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    if message.text == "⬅️ بازگشت به منوی اصلی":
        await state.clear()
        await message.answer("عضویت در گروه لغو شد.", reply_markup=builders.get_user_keyboard())
        return

    group_code = message.text
    if not group_code or not group_code.isdigit() or len(group_code) != 5:
        await message.answer(
            "فرمت نامعتبر. لطفاً یک کد ۵ رقمی وارد کنید.",
            reply_markup=builders.get_user_cancel_keyboard()
        )
        return

    group = await crud.get_group_by_code(session, group_code)

    if not group:
        await message.answer(
            "⚠️ گروهی با این کد یافت نشد. لطفاً دوباره تلاش کنید.",
            reply_markup=builders.get_user_cancel_keyboard()
        )
        return

    active_members = await crud.get_group_active_members(session, group.id)
    if len(active_members) >= 5:
        await message.answer("⚠️ ظرفیت این گروه تکمیل شده است (۵ عضو).")
        await state.clear()
        await message.answer("در حال بازگشت به منوی اصلی.", reply_markup=builders.get_user_keyboard())
        return

    if not active_members:
        await message.answer("⚠️ این گروه هیچ عضو فعالی برای تایید درخواست شما ندارد.")
        await state.clear()
        await message.answer("در حال بازگشت به منوی اصلی.", reply_markup=builders.get_user_keyboard())
        return

    requester = await crud.get_user_by_tg_id(session, message.from_user.id)
    if not requester or not requester.name:
        await message.answer(
            "⚠️ **عملیات ناموفق!**\n"
            "اطلاعات کاربری شما (نام، شماره دانشجویی) در سیستم ما ثبت نشده است.\n\n"
            "لطفاً ابتدا از بخش «ایجاد گروه جدید» برای ثبت اطلاعات خود استفاده کنید، سپس «اتمام افزودن اعضا» را بزنید و مجدداً برای عضویت تلاش کنید.",
            parse_mode="Markdown"
        )
        await state.clear()
        return

    request_kb = inline.get_join_request_keyboard(requester.telegram_id, group.id)

    for member in active_members:
        try:
            await bot.send_message(
                chat_id=member.telegram_id,
                text=f"**درخواست عضویت در گروه**\n\n"
                     f"کاربر **{requester.name} {requester.family_name}** (شماره دانشجویی: `{requester.student_id}`) قصد پیوستن به گروه شما را دارد.\n\n"
                     "آیا موافقت می‌کنید؟ (تایید تنها یک نفر کافی است)",
                parse_mode="Markdown",
                reply_markup=request_kb
            )
        except TelegramBadRequest:
            pass

    await message.answer(
        f"✅ درخواست شما برای تمام {len(active_members)} عضو گروه **{group.group_code}** ارسال شد.\n"
        "در صورت پذیرش، به شما اطلاع داده خواهد شد.",
        parse_mode="Markdown"
    )
    await state.clear()
    await message.answer("در حال بازگشت به منوی اصلی.", reply_markup=builders.get_user_keyboard())


# --- 3. جدول امتیازات ---

@user_router.message(F.text == "جدول امتیازات")
async def user_leaderboard(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    data = await crud.get_leaderboard_and_user_rank(session, message.from_user.id)

    if data['total_groups'] == 0:
        await message.answer("🏆 **جدول امتیازات** 🏆\n\nجدول امتیازات در حال حاضر خالی است!")
        return

    response = "🏆 **جدول امتیازات (۵ گروه برتر)** 🏆\n\n"

    for group in data['top_5']:
        response += f"**{group.rank}.** گروه `{group.group_code}` - {group.score} امتیاز\n"

    response += "\n--------------------\n\n"

    if data['user_group_rank']:
        response += f"**گروه شما (رتبه {data['user_group_rank']})**\n"
        response += f"امتیاز: **{data['user_group_score']}**\n"

        if data['gap_to_first'] == 0:
            response += "شما در رتبه اول قرار دارید! 🥇\n"
        elif data['all_scores_zero']:
            response += "امتیاز همه‌ی گروه‌ها صفر است.\n"
        else:
            response += f"اختلاف با رتبه اول: **{data['gap_to_first']}** امتیاز\n"
    else:
        response += "شما در حال حاضر عضو هیچ گروهی نیستید.\n"

    await message.answer(response, parse_mode="Markdown")


# --- 4. آخرین اخبار ---

@user_router.message(F.text == "آخرین اخبار")
async def user_latest_news(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    news = await crud.get_latest_news(session)

    if news and (news.file_id or news.caption):
        try:
            if news.file_id:
                await message.answer_photo(
                    photo=news.file_id,
                    caption=news.caption,
                    parse_mode="Markdown"
                )
            else:  # اخبار فقط متنی
                await message.answer(
                    news.caption,
                    parse_mode="Markdown"
                )
        except TelegramBadRequest:
            await message.answer("امکان بازیابی آخرین خبر وجود ندارد. ممکن است منقضی شده باشد.")
    else:
        await message.answer("در حال حاضر هیچ خبری وجود ندارد.")


# --- 5. نمایش اطلاعات گروه من ---

@user_router.message(F.text == "نمایش اطلاعات گروه من")
async def user_show_group_info(message: Message, state: FSMContext, session: AsyncSession):
    await state.clear()

    data = await crud.get_group_and_members(session, message.from_user.id)

    if not data:
        await message.answer("شما در حال حاضر عضو فعال هیچ گروهی نیستید.")
        return

    group, members = data

    rank_data = await crud.get_leaderboard_and_user_rank(session, message.from_user.id)

    response = f"**اطلاعات گروه شما**\n\n"
    response += f"کد گروه: `{group.group_code}`\n"
    response += f"امتیاز: **{group.score}**\n"
    response += f"رتبه: **{rank_data.get('user_group_rank', 'N/A')}** از {rank_data.get('total_groups', 0)}\n\n"
    response += f"**اعضا ({len(members)}/5):**\n"

    for user in members:
        response += f"  - **{user.name} {user.family_name}**\n"
        response += f"    شماره دانشجویی: `{user.student_id}`\n"
        response += f"    آیدی تلگرام: `{user.telegram_id}`\n"

    response += "\n"
    response += "می‌توانید اطلاعات اعضا را ویرایش کنید، عضو جدید اضافه کنید یا گروه را ترک کنید."

    await message.answer(
        response,
        parse_mode="Markdown",
        reply_markup=inline.get_group_members_edit_keyboard(members, group.id)
    )


@user_router.callback_query(F.data.startswith("edit_member:"))
async def user_edit_member_start(cb: CallbackQuery, state: FSMContext):
    user_id_to_edit = int(cb.data.split(":")[-1])

    await state.set_state(UserPanel.EditMember_AwaitDetails)
    await state.update_data(user_id_to_edit=user_id_to_edit)

    await cb.answer()
    await cb.message.answer(
        f"لطفاً اطلاعات **جدید** کاربر با آیدی `{user_id_to_edit}` را ارسال کنید.\n"
        "از همان فرمت ۴ خطی استفاده کنید:\n\n"
        "شماره دانشجویی\n"
        "آیدی عددی تلگرام\n"
        "نام\n"
        "نام خانوادگی\n\n"
        f"**مهم:** آیدی تلگرام *باید* همان `{user_id_to_edit}` باقی بماند!",
        parse_mode="Markdown",
        reply_markup=builders.get_user_cancel_keyboard()
    )


@user_router.callback_query(F.data.startswith("add_member:"))
async def user_add_member_from_info(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    group_id = int(cb.data.split(":")[-1])

    active_members = await crud.get_group_active_members(session, group_id)
    if len(active_members) >= 5:
        await cb.answer("ظرفیت گروه شما تکمیل شده است (۵ عضو).", show_alert=True)
        return

    await state.set_state(UserPanel.CreateGroup_AwaitNewMember)
    await state.update_data(group_id=group_id)

    await cb.answer()
    await cb.message.answer(
        "لطفاً اطلاعات عضو جدید را در **۴ خط** ارسال کنید:\n\n"
        "شماره دانشجویی\n"
        "آیدی عددی تلگرام\n"
        "نام\n"
        "نام خانوادگی",
        parse_mode="Markdown",
        reply_markup=builders.get_group_creation_keyboard()
    )


@user_router.message(UserPanel.EditMember_AwaitDetails)
async def user_edit_member_receive_details(message: Message, state: FSMContext, session: AsyncSession):
    if message.text == "⬅️ بازگشت به منوی اصلی":
        await state.clear()
        await message.answer("ویرایش لغو شد.", reply_markup=builders.get_user_keyboard())
        return

    data = await state.get_data()
    user_id_to_edit = data['user_id_to_edit']

    try:
        details = parse_user_details(message.text)
    except ValueError as e:
        await message.answer(f"⚠️ **فرمت نامعتبر:** {e}\nلطفاً دوباره تلاش کنید.")
        return

    if details['telegram_id'] != user_id_to_edit:
        await message.answer(
            f"⚠️ **آیدی تلگرام مطابقت ندارد!**\n"
            f"شما در حال ویرایش کاربر `{user_id_to_edit}` هستید، اما آیدی `{details['telegram_id']}` را ارائه دادید.\n"
            "آیدی تلگرام قابل تغییر نیست. لطفاً دوباره تلاش کنید.",
            parse_mode="Markdown"
        )
        return

    editor_group = await crud.get_active_group_for_user(session, message.from_user.id)
    target_group = await crud.get_active_group_for_user(session, user_id_to_edit)

    if not editor_group or not target_group or editor_group.id != target_group.id:
        await message.answer("خطا: شما دیگر نمی‌توانید این کاربر را ویرایش کنید. گروه شما ممکن است تغییر کرده باشد.")
        await state.clear()
        return

    updated_user = await crud.update_user_details(
        session=session,
        telegram_id=details['telegram_id'],
        student_id=details['student_id'],
        name=details['name'],
        family_name=details['family_name']
    )

    await message.answer(
        f"✅ **اطلاعات به‌روزرسانی شد** برای {updated_user.name} {updated_user.family_name}.",
        reply_markup=builders.get_user_keyboard()
    )
    await state.clear()


# --- هندلرهای "ترک گروه" ---

@user_router.callback_query(F.data.startswith("leave_group_start:"))
async def user_leave_group_start(cb: CallbackQuery, state: FSMContext):
    group_id = int(cb.data.split(":")[-1])

    await cb.answer()
    await cb.message.answer(
        "**آیا برای ترک این گروه مطمئن هستید؟**\n\n"
        "این عمل دائمی است. اگر شما آخرین عضو باشید، گروه حذف خواهد شد.",
        parse_mode="Markdown",
        reply_markup=inline.get_leave_group_confirm_keyboard(group_id)
    )


@user_router.callback_query(F.data.startswith("leave_group_confirm:"))
async def user_leave_group_confirm(cb: CallbackQuery, state: FSMContext, session: AsyncSession):
    action = cb.data.split(":")[1]

    if action == "no":
        await cb.answer("لغو شد")
        await cb.message.edit_text("عملیات ترک گروه لغو شد.")
        return

    group_id = int(cb.data.split(":")[-1])

    group = await crud.get_active_group_for_user(session, cb.from_user.id)
    if not group or group.id != group_id:
        await cb.answer("خطا")
        await cb.message.edit_text("خطا: شما دیگر عضو این گروه نیستید.")
        return

    success = await crud.leave_group_and_cleanup(session, cb.from_user.id, group_id)

    if success:
        await cb.answer("شما گروه را ترک کردید.")
        await cb.message.edit_text(f"شما با موفقیت گروه **{group.group_code}** را ترک کردید.", parse_mode="Markdown")
    else:
        await cb.answer("خطا")
        await cb.message.edit_text("خطایی هنگام تلاش برای ترک گروه رخ داد.")


# --- هندلرهای عمومی Callback (دعوت و عضویت) ---

@user_router.callback_query(F.data.startswith("group_invite:"))
async def user_handle_group_invite(cb: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot):
    await state.clear()

    action, group_id_str = cb.data.split(":")[1:]
    group_id = int(group_id_str)
    user_id = cb.from_user.id

    group = await session.get(crud.Group, group_id)
    if not group:
        await cb.answer("این گروه دیگر وجود ندارد.", show_alert=True)
        await cb.message.edit_text("این دعوت‌نامه نامعتبر است (گروه یافت نشد).")
        return

    if action == "accept":
        existing_group = await crud.get_active_group_for_user(session, user_id)
        if existing_group:
            await cb.answer(f"شما در حال حاضر عضو گروه {existing_group.group_code} هستید!", show_alert=True)
            await cb.message.edit_text(
                f"شما در حال حاضر عضو فعال گروه {existing_group.group_code} هستید. نمی‌توانید عضو گروه دیگری شوید.")
            await crud.decline_pending_member(session, user_id, group_id)
            return

        success = await crud.activate_pending_member(session, user_id, group_id)

        if success:
            await cb.answer("به گروه خوش آمدید!", show_alert=True)
            await cb.message.edit_text(f"✅ شما با موفقیت به گروه **{group.group_code}** پیوستید!",
                                       parse_mode="Markdown")

            members = await crud.get_group_active_members(session, group_id)
            for member in members:
                if member.telegram_id != user_id:
                    try:
                        await bot.send_message(
                            member.telegram_id,
                            f"🎉 **عضو جدید!**\n{cb.from_user.full_name} دعوت شما را پذیرفت و به گروه پیوست."
                        )
                    except TelegramBadRequest:
                        pass
        else:
            await cb.answer("ظرفیت این گروه تکمیل شده است!", show_alert=True)
            await cb.message.edit_text("متاسفانه، ظرفیت گروه در زمانی که شما در انتظار بودید، تکمیل شد.")

    else:
        await crud.decline_pending_member(session, user_id, group_id)
        await cb.answer("دعوت‌نامه رد شد.", show_alert=True)
        await cb.message.edit_text("شما دعوت‌نامه را رد کردید.")


@user_router.callback_query(F.data.startswith("join_request:"))
async def user_handle_join_request(cb: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot):
    approver_id = cb.from_user.id
    action, group_id_str, requester_id_str = cb.data.split(":")[1:]
    group_id = int(group_id_str)
    requester_id = int(requester_id_str)

    approver_group = await crud.get_active_group_for_user(session, approver_id)
    if not approver_group or approver_group.id != group_id:
        await cb.answer("شما مجاز به تایید این درخواست نیستید.", show_alert=True)
        return

    requester = await crud.get_user_by_tg_id(session, requester_id)
    if not requester:
        await cb.answer("این کاربر دیگر وجود ندارد.", show_alert=True)
        await cb.message.edit_text("این درخواست نامعتبر است (کاربر یافت نشد).")
        return

    try:
        await cb.message.edit_text(
            f"**درخواست عضویت مدیریت شد**\n"
            f"درخواست از: {requester.name} {requester.family_name}\n"
            f"مدیریت توسط: {cb.from_user.full_name}\n"
            f"**تصمیم: {action.upper()}**",
            parse_mode="Markdown",
            reply_markup=None
        )
    except TelegramBadRequest:
        pass

    if action == "accept":
        existing_group = await crud.get_active_group_for_user(session, requester_id)
        if existing_group:
            await cb.answer(f"{requester.name} قبلاً به گروه دیگری پیوسته است!", show_alert=True)
            return

        active_members = await crud.get_group_active_members(session, group_id)
        if len(active_members) >= 5:
            await cb.answer("گروه شما اکنون پر است!", show_alert=True)
            return

        await crud.add_pending_member_to_group(
            session=session,
            group_id=group_id,
            tg_id=requester.telegram_id,
            student_id=requester.student_id,
            name=requester.name,
            family_name=requester.family_name
        )
        await crud.activate_pending_member(session, requester_id, group_id)

        await cb.answer("کاربر تایید و اضافه شد!", show_alert=True)

        await bot.send_message(requester_id,
                               f"✅ درخواست شما برای پیوستن به گروه **{approver_group.group_code}** **تایید شد**!",
                               parse_mode="Markdown")

        for member in active_members:
            if member.telegram_id != approver_id:
                try:
                    await bot.send_message(member.telegram_id,
                                           f"**درخواست عضویت تایید شد**\n{requester.name} توسط {cb.from_user.full_name} تایید شد و به گروه پیوست.")
                except TelegramBadRequest:
                    pass

    else:
        await cb.answer("کاربر رد شد.", show_alert=True)
        await bot.send_message(requester_id,
                               f"❌ درخواست شما برای پیوستن به گروه **{approver_group.group_code}** **رد شد**.",
                               parse_mode="Markdown")


# --- هندلر عکس کاربر ---
@user_router.message(F.photo)
async def on_user_photo(message: Message, session: AsyncSession, bot: Bot, state: FSMContext):
    current_state = await state.get_state()
    if current_state is not None:
        return

    user = await crud.get_or_create_user(session, message.from_user.id)
    if not user.name or not user.family_name:
        return

    count = await crud.get_user_photo_count_24h(session, user.telegram_id)
    if count >= 3:
        return

    await crud.log_user_photo(session, user.telegram_id)

    caption = f"عکس از: {user.name} {user.family_name} (آیدی تلگرام: {user.telegram_id})"

    for admin_id in settings.admin_ids_set:
        try:
            await bot.send_photo(
                chat_id=admin_id,
                photo=message.photo[-1].file_id,
                caption=caption
            )
        except Exception:
            pass


@user_router.message(F.sticker | F.voice | F.video | F.video_note | F.document | F.gif)
async def on_user_unsupported_media(message: Message, state: FSMContext):
    """
    سایر مدیاها را دریافت کرده و نادیده می‌گیرد.
    """
    current_state = await state.get_state()
    if current_state is None:
        return