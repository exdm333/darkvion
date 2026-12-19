from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import NavigationAction, NavigationCD
from ...keyboards.inline.user import premium_kb

from html import escape


premium_router = Router(name='premium')


@premium_router.message(Command('premium'))
@premium_router.callback_query(NavigationCD.filter(F.action == NavigationAction.PREMIUM))
async def cmd_premium(
    event: Message | CallbackQuery,
    i18n: I18nContext
) -> None:
    bot_data = await event.bot.me()
    bot_name = escape(bot_data.full_name)
    text = i18n(
        'premium-text',
        bot_name=bot_name
    )
    if isinstance(event, Message):
        await event.answer(text, reply_markup=premium_kb(i18n))
    elif isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, reply_markup=premium_kb(i18n))