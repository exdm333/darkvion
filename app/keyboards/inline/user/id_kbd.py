from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CopyTextButton

from aiogram_i18n import I18nContext


def id_kb(i18n: I18nContext, id: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('id-btn-copy'),
                                 copy_text=CopyTextButton(text=str(id)))
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)