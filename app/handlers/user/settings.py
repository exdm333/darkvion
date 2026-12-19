from html import escape

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, CommandObject
from aiogram_i18n import I18nContext

from ...callbacks import (
    ProfileAction, ProfileCD,
    NavigationAction, NavigationCD
)
from ...commands.parser import valid_prefix
from ...database.repositories import UserRepository
from ...ui.user.settings.settings_rich import cmd_settings_rich


settings_router = Router(name='settings')


@settings_router.message(Command('settings', 'settigns'))
@settings_router.callback_query(ProfileCD.filter(F.action == ProfileAction.SETTINGS))
@settings_router.callback_query(NavigationCD.filter(F.action == NavigationAction.SETTINGS))
async def cmd_settings(
    event: Message | CallbackQuery,
    user_repo: UserRepository,
    i18n: I18nContext
) -> None:
    user = event.from_user
    user_data = await user_repo.get_user(telegram_id=user.id)
    if not user_data:
        await event.answer('/start')
        return
    rich_message = cmd_settings_rich(
        i18n,
        lang=user_data.language_code,
        command_prefix=user_data.command_prefix,
        notify_on_delete=user_data.notify_on_delete,
        notify_on_edit=user_data.notify_on_edit
    )
    if isinstance(event, Message):
        await event.answer_rich(rich_message)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )


@settings_router.message(Command('prefix'), F.chat.type == 'private')
async def cmd_prefix(
    event: Message,
    command: CommandObject,
    user_repo: UserRepository,
    i18n: I18nContext
) -> None:
    prefix = command.args
    if prefix == 'default':
        prefix = None
    elif not valid_prefix(prefix):
        await event.answer(i18n('prefix-help'))
        return
    user = await user_repo.get_user(telegram_id=event.from_user.id)
    if not user:
        await event.answer('/start')
        return
    await user_repo.update_user(user.telegram_id, command_prefix=prefix)
    await event.answer(i18n('prefix-saved', prefix=escape(prefix or '. / !')))
