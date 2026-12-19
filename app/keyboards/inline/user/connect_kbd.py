from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CopyTextButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import NavigationAction, NavigationCD


def connect_kb(i18n: I18nContext, bot_username: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('connect-btn-copy-username', bot_username=bot_username),
                                 copy_text=CopyTextButton(text=str(bot_username)))
        ],
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.START).pack(),
                                 style=ButtonStyle.PRIMARY),
            InlineKeyboardButton(text=i18n('btn-next'),
                                 callback_data=NavigationCD(action=NavigationAction.PIN).pack(),
                                 style=ButtonStyle.SUCCESS)
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)