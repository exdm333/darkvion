from aiogram.filters.callback_data import CallbackData

from enum import StrEnum


class StartAction(StrEnum):
    HELP = 'help'
    PROFILE = 'profile'
    ABOUT = 'about_us'


class StartCD(CallbackData, prefix='start'):
    action: StartAction