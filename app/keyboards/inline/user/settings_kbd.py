from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    SettingsAction, SettingsCD
)


def settings_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('settings-btn-change-language'),
                                 callback_data=SettingsCD(action=SettingsAction.CHANGE_LANGUAGE).pack())
        ],
        [
            InlineKeyboardButton(text=i18n('settings-btn-notifications'),
                                 callback_data=SettingsCD(action=SettingsAction.NOTIFICATIONS).pack())
        ],
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.PROFILE).pack(),
                                 style=ButtonStyle.PRIMARY)
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)