from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ButtonStyle

from aiogram_i18n import I18nContext

from ....callbacks import (
    SettingsAction, SettingsCD,
    NavigationAction, NavigationCD
)


def change_lang_kb(i18n: I18nContext, lang: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=f'{'✅' if lang == 'ru' else '🇷🇺'} Русский',
                                 callback_data=SettingsCD(action=SettingsAction.LANGUAGE, language='ru').pack(),
                                 style=ButtonStyle.SUCCESS if lang == 'ru' else None),
            InlineKeyboardButton(text=f'{'✅' if lang == 'en' else '🇺🇸'} English',
                                 callback_data=SettingsCD(action=SettingsAction.LANGUAGE, language='en').pack(),
                                 style=ButtonStyle.SUCCESS if lang == 'en' else None)
        ],
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.SETTINGS).pack(),
                                 style=ButtonStyle.PRIMARY)
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def change_lang_process_kb(i18n: I18nContext) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text=i18n('btn-back'),
                                 callback_data=NavigationCD(action=NavigationAction.CHANGE_LANGUAGE).pack(),
                                 style=ButtonStyle.PRIMARY)
        ],
        [
            InlineKeyboardButton(text=i18n('btn-start'),
                                 callback_data=NavigationCD(action=NavigationAction.START).pack(),
                                 style=ButtonStyle.PRIMARY)
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)