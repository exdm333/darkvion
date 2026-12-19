from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import NavigationAction, NavigationCD
from ...ui.user.connect_rich import cmd_connect_rich

from html import escape


connect_router = Router(name='connect')


@connect_router.message(Command('connect'))
@connect_router.callback_query(NavigationCD.filter(F.action == NavigationAction.CONNECT))
async def cmd_connect(
    event: Message | CallbackQuery,
    i18n: I18nContext
) -> None:
    bot_data = await event.bot.me()
    rich_message = cmd_connect_rich(
        i18n=i18n,
        bot_name=escape(bot_data.full_name),
        bot_username=escape(bot_data.username)
    )
    if isinstance(event, Message):
        await event.answer_rich(rich_message)
    elif isinstance(event, CallbackQuery):
        await event.answer()
        if isinstance(event.message, Message):
            await event.message.edit_text(
                rich_message=rich_message
            )