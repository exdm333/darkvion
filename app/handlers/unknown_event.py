from aiogram import Router
from aiogram.types import Message, CallbackQuery
from aiogram_i18n import I18nContext


unknown_event_router = Router(name='unknown_event')


@unknown_event_router.message()
@unknown_event_router.callback_query()
async def cmd_unknown_event(
    event: Message | CallbackQuery,
    i18n: I18nContext
) -> None:
    if isinstance(event, Message):
        await event.reply(i18n('unknown-event-text'))
    elif isinstance(event, CallbackQuery):
        await event.answer(i18n('unknown-event-text'), show_alert=True)