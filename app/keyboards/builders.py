from aiogram.utils.keyboard import ReplyKeyboardBuilder
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


def get_admin_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید اصلی ادمین را برمی‌گرداند.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="انتخاب گروه"),
        KeyboardButton(text="آپلود خبر")
    )
    builder.row(
        KeyboardButton(text="نمایش اطلاعات تمام گروه‌ها")
    )
    return builder.as_markup(resize_keyboard=True)


def get_user_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید اصلی کاربر عادی را برمی‌گرداند.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="ایجاد گروه جدید"),
        KeyboardButton(text="عضویت در گروه")
    )
    builder.row(
        KeyboardButton(text="جدول امتیازات")
    )
    builder.row(
        KeyboardButton(text="آخرین اخبار"),
        KeyboardButton(text="نمایش اطلاعات گروه من")
    )
    return builder.as_markup(resize_keyboard=True)


def get_admin_group_selected_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید ادمین پس از انتخاب موفقیت‌آمیز گروه.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="افزایش امتیاز"),
        KeyboardButton(text="کاهش امتیاز")
    )
    builder.row(
        KeyboardButton(text="⬅️ بازگشت به پنل ادمین")
    )
    return builder.as_markup(resize_keyboard=True)


def get_admin_cancel_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید ساده "بازگشت" برای زیرمنوهای ادمین.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="⬅️ بازگشت به پنل ادمین")
    )
    return builder.as_markup(resize_keyboard=True)


def get_admin_score_entry_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید برای صفحه ورود امتیاز، امکان بازگشت به منوی گروه.

    --- اصلاحیه ---
    متن دکمه با هندلر هماهنگ شد.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="⬅️ بازگشت به منوی گروه")
    )
    return builder.as_markup(resize_keyboard=True)


def get_group_creation_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید کاربر هنگام افزودن اعضا به گروه جدید.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="اضافه کردن عضو جدید")
    )
    builder.row(
        KeyboardButton(text="✅ اتمام افزودن اعضا")
    )
    return builder.as_markup(resize_keyboard=True)


def get_user_cancel_keyboard() -> ReplyKeyboardMarkup:
    """
    صفحه کلید ساده "بازگشت" برای زیرمنوهای کاربر.
    """
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="⬅️ بازگشت به منوی اصلی")
    )
    return builder.as_markup(resize_keyboard=True)