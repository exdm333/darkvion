from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    StartAction, StartCD
)


def start_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('btn-next'),
                                 callback_data=NavigationCD(action=NavigationAction.CONNECT).pack(),
                                 style=ButtonStyle.SUCCESS)
        ],
        [
            InlineKeyboardButton(text=i18n('start-btn-help'),
                                 callback_data=StartCD(action=StartAction.HELP).pack()),
            InlineKeyboardButton(text=i18n('start-btn-profile'),
                                 callback_data=StartCD(action=StartAction.PROFILE).pack())
        ],
        [
            InlineKeyboardButton(text=i18n('start-btn-about'),
                                 callback_data=StartCD(action=StartAction.ABOUT).pack())
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)