from aiogram.filters.callback_data import CallbackData

from enum import StrEnum


class NavigationAction(StrEnum):
    START = 'start'
    CONNECT = 'connect'
    PIN = 'pin'
    PREMIUM = 'premium'
    PROFILE = 'profile'
    SETTINGS = 'settings'
    CHANGE_LANGUAGE = 'change_language'


class NavigationCD(CallbackData, prefix='to'):
    action: NavigationAction