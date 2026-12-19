from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    SettingsAction, SettingsCD
)


def notifications_kb(
    i18n: I18nContext,
    notify_on_delete: bool,
    notify_on_edit: bool
) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('notifications-btn-delete'),
                                 callback_data=SettingsCD(action=SettingsAction.NOTIFY, notify_status=notify_on_delete).pack(),
                                 style=(ButtonStyle.SUCCESS if notify_on_delete is True else None))
        ],
        [
            InlineKeyboardButton(text=i18n('notifications-btn-edit'),
                                 callback_data=SettingsCD(action=SettingsAction.NOTIFY, notify_status=notify_on_edit).pack(),
                                 style=(ButtonStyle.SUCCESS if notify_on_edit is True else None))
        ],
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.SETTINGS).pack(),
                                 style=ButtonStyle.PRIMARY)
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)