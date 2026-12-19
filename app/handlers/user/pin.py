from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from aiogram_i18n import I18nContext

from ...callbacks import NavigationAction, NavigationCD
from ...keyboards.inline.user import pin_kb

from html import escape


pin_router = Router(name='pin')


@pin_router.message(Command('pin'))
@pin_router.callback_query(NavigationCD.filter(F.action == NavigationAction.PIN))
async def cmd_pin(
    event: Message | CallbackQuery,
    i18n: I18nContext
) -> None:
    bot_data = await event.bot.me()
    bot_name = escape(bot_data.full_name)
    text = i18n(
        'pin-text',
        bot_name=bot_name
    )
    if isinstance(event, Message):
        await event.answer(text, reply_markup=pin_kb(i18n))
    elif isinstance(event, CallbackQuery):
        await event.answer()
        await event.message.edit_text(text, reply_markup=pin_kb(i18n))