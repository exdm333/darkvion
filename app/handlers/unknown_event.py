from aiogram import F, Router
from aiogram.types import Message, CallbackQuery
from aiogram_i18n import I18nContext

from ..core import settings
from ..keyboards.inline.user import app_button

unknown_event_router = Router(name='unknown_event')


@unknown_event_router.message(F.chat.type == 'private', ~F.text.startswith('/'))
@unknown_event_router.callback_query()
async def cmd_unknown_event(event: Message | CallbackQuery, i18n: I18nContext) -> None:
    if isinstance(event, CallbackQuery):
        # Old inline keyboards may still be present in Telegram history.
        await event.answer()
        if not isinstance(event.message, Message) or event.message.chat.type != 'private':
            return
        event = event.message
    if settings.ADMIN_WEBAPP_URL:
        await event.answer('Darkvion', reply_markup=app_button(i18n('start-btn-app')))
    else:
        await event.answer(i18n('app-unavailable'))
