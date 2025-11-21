from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List
from app.db.models import User


def get_news_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ بله، منتشر شود", callback_data="news_confirm:yes"),
        InlineKeyboardButton(text="❌ خیر، لغو شود", callback_data="news_confirm:no")
    )
    return builder.as_markup()


def get_group_invite_keyboard(group_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ پذیرش دعوت", callback_data=f"group_invite:accept:{group_id}"),
        InlineKeyboardButton(text="❌ رد دعوت", callback_data=f"group_invite:decline:{group_id}")
    )
    return builder.as_markup()


def get_join_request_keyboard(requester_user_id: int, group_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ پذیرش کاربر",
            callback_data=f"join_request:accept:{group_id}:{requester_user_id}"
        ),
        InlineKeyboardButton(
            text="❌ رد کاربر",
            callback_data=f"join_request:decline:{group_id}:{requester_user_id}"
        )
    )
    return builder.as_markup()


def get_group_members_edit_keyboard(members: List[User], group_id: int) -> InlineKeyboardMarkup:
    """
    Removed names from buttons.
    """
    builder = InlineKeyboardBuilder()
    for user in members:
        builder.row(
            InlineKeyboardButton(
                text=f"ویرایش: {user.student_id}", # Only showing Student ID
                callback_data=f"edit_member:{user.telegram_id}"
            )
        )

    builder.row(InlineKeyboardButton(text=" ", callback_data="ignore"))

    builder.row(
        InlineKeyboardButton(
            text="➕ افزودن عضو جدید",
            callback_data=f"add_member:{group_id}"
        )
    )
    builder.row(
        InlineKeyboardButton(
            text="❌ ترک کردن گروه",
            callback_data=f"leave_group_start:{group_id}"
        )
    )
    return builder.as_markup()


def get_leave_group_confirm_keyboard(group_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="❗️ بله، ترک می‌کنم", callback_data=f"leave_group_confirm:yes:{group_id}"),
        InlineKeyboardButton(text="خیر، می‌مانم", callback_data=f"leave_group_confirm:no")
    )
    return builder.as_markup()