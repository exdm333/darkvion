from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import NavigationAction, NavigationCD


def pin_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.CONNECT).pack(),
                                 style=ButtonStyle.PRIMARY),
            InlineKeyboardButton(text=i18n('btn-next'),
                                 callback_data=NavigationCD(action=NavigationAction.PREMIUM).pack(),
                                 style=ButtonStyle.SUCCESS)
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)