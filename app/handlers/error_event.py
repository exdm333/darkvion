from aiogram import Router
from aiogram.types import ErrorEvent

from aiogram_i18n import I18nContext

import logging


error_event_router = Router(name='error_event')
logger = logging.getLogger(__name__)


@error_event_router.errors()
async def cmd_error_event(
    event: ErrorEvent,
    i18n: I18nContext | None = None
) -> None:
    update = event.update

    if i18n is not None:
        try:
            text = i18n('error-event-text')
        except Exception:
            text = 'An error occurred. Please try again later.'
    else:
        text = 'An error occurred. Please try again later.'
    
    user = None

    try:
        if update.message:
            user = update.message.from_user
            await update.message.reply(text)
        elif update.callback_query:
            user = update.callback_query.from_user
            await update.callback_query.answer(text, show_alert=True)
    except Exception:
        logger.exception('Failed to notify user about error.')

    user_id = user.id if user else 'unknown_id'
    if not (update.message or update.callback_query):
        logger.error('Unhandled update type.', exc_info=event.exception)
    else:
        logger.error(f'Error for user - {user_id}', exc_info=event.exception)