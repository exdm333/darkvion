from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import (
    SettingsAction, SettingsCD,
    NavigationAction, NavigationCD
)
from ...database.repositories import UserRepository
from ...keyboards.inline.user import change_lang_kb, change_lang_process_kb
from ...ui.user.settings.change_lang_rich import cmd_change_lang_rich
from ...ui.user.settings.change_lang_success_rich import cmd_change_lang_success_rich


change_language_router = Router(name='change_language')


@change_language_router.message(Command('language'))
@change_language_router.callback_query(SettingsCD.filter(F.action == SettingsAction.CHANGE_LANGUAGE))
@change_language_router.callback_query(NavigationCD.filter(F.action == NavigationAction.CHANGE_LANGUAGE))
async def cmd_change_language(
    event: Message | CallbackQuery,
    i18n: I18nContext,
    user_repo: UserRepository
) -> None:
    user = event.from_user
    user_data = await user_repo.get_user(telegram_id=user.id)
    rich_message = cmd_change_lang_rich(
        i18n,
        lang=user_data.language_code
    )
    if isinstance(event, Message):
        await event.answer_rich(rich_message)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )


@change_language_router.callback_query(SettingsCD.filter(F.action == SettingsAction.LANGUAGE))
async def cmd_change_language_process(
    event: CallbackQuery,
    callback_data: SettingsCD,
    i18n: I18nContext,
    user_repo: UserRepository
) -> None:
    user = event.from_user
    user_data = await user_repo.get_user(telegram_id=user.id)
    locale = callback_data.language
    rich_message = cmd_change_lang_success_rich(i18n)
    if user_data.language_code == locale:
        await event.answer(i18n('settings-language-rejected'), show_alert=True)
    else:
        await user_repo.update_user(user.id, language_code=locale)
        await i18n.set_locale(locale)
        await event.answer()
        await event.message.edit_text(rich_message=rich_message)
