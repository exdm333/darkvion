from aiogram.filters.callback_data import CallbackData

from enum import StrEnum


class ProfileAction(StrEnum):
    SETTINGS = 'settings'


class ProfileCD(CallbackData, prefix='profile'):
    action: ProfileAction