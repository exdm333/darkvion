from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    ProfileAction, ProfileCD
)


def profile_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('profile-btn-settings'),
                                 callback_data=ProfileCD(action=ProfileAction.SETTINGS).pack())
        ],
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.START).pack(),
                                 style=ButtonStyle.PRIMARY)
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)