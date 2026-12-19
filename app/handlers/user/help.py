from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import StartAction, StartCD
from ...keyboards.inline.user import help_kb

from html import escape


help_router = Router(name='help')


@help_router.message(Command('help'))
@help_router.callback_query(StartCD.filter(F.action == StartAction.HELP))
async def cmd_help(
    event: Message | CallbackQuery,
    i18n: I18nContext
) -> None:
    bot_data = await event.bot.me()
    bot_name = escape(bot_data.full_name)
    text = i18n(
        'help-text',
        bot_name=bot_name
    )
    if isinstance(event, Message):
        await event.answer(text, reply_markup=help_kb(i18n))
    elif isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, reply_markup=help_kb(i18n))