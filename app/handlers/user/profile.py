from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import (
    StartAction, StartCD,
    NavigationAction, NavigationCD
)
from ...database.repositories import UserRepository
from ...utils import format_datetime
from ...ui.user.profile_rich import cmd_profile_rich

from html import escape


profile_router = Router(name='profile')


@profile_router.message(Command('profile'))
@profile_router.callback_query(StartCD.filter(F.action == StartAction.PROFILE))
@profile_router.callback_query(NavigationCD.filter(F.action == NavigationAction.PROFILE))
async def cmd_profile(
    event: Message | CallbackQuery,
    i18n: I18nContext,
    user_repo: UserRepository
) -> None:
    user = event.from_user
    user_data = await user_repo.get_user(telegram_id=user.id)
    bot_data = await event.bot.me()
    rich_message = cmd_profile_rich(
        i18n=i18n,
        bot_name=bot_data.full_name,
        telegram_id=str(user.id),
        full_name=user.full_name,
        username=user.username,
        created_at=format_datetime(user_data.created_at, i18n)
    )
    if isinstance(event, Message):
        await event.answer_rich(rich_message)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )