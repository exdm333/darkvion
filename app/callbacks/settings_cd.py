from aiogram.filters.callback_data import CallbackData

from enum import StrEnum


class SettingsAction(StrEnum):
    CHANGE_LANGUAGE = 'change_lang'
    LANGUAGE = 'lang'
    NOTIFICATIONS = 'notifications'
    TOGGLE_NOTIFICATIONS = 'toggle_notification'


class NotificationType(StrEnum):
    DELETE = 'delete'
    EDIT = 'edit'


class SettingsCD(CallbackData, prefix='settings'):
    action: SettingsAction
    language: str | None = None
    notification: NotificationType | None = None