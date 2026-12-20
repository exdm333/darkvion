import asyncio
import logging
from weakref import WeakValueDictionary

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram_i18n import I18nContext
from sqlalchemy.ext.asyncio import AsyncSession

from ...core import settings
from ...database.models import Message, Notification
from ...keyboards.inline.user import app_button

logger = logging.getLogger(__name__)
_delivery_locks: WeakValueDictionary[int, asyncio.Lock] = WeakValueDictionary()


def snapshot(message: Message) -> dict:
    return {'type': message.content_type, 'text': message.message_text, 'data': message.message_data}


async def publish(
    session: AsyncSession, bot: Bot, i18n: I18nContext, events: list[Notification]
) -> None:
    if not events:
        return
    session.add_all(events)
    # Links must already work when the Telegram message arrives.
    await session.commit()
    for event in events:
        markup = None
        if settings.ADMIN_WEBAPP_URL:
            markup = app_button(i18n('app-view'), f'notifications/{event.id}')
        try:
            await bot.send_message(
                chat_id=event.telegram_id, text=i18n('app-' + event.kind), reply_markup=markup
            )
        except TelegramAPIError:
            logger.warning('Could not deliver notification %s', event.id)


async def publish_edit(
    session: AsyncSession, bot: Bot, i18n: I18nContext, history: Notification
) -> None:
    # Commit the history before contacting Telegram. Serialize delivery per message
    # without keeping the database row locked during a network request.
    await session.commit()
    lock = _delivery_locks.setdefault(history.id, asyncio.Lock())
    async with lock:
        count = len(history.versions) - 1
        if count > 1 and history.notice_id is None:
            # The first edit might still have been sending when we read the row.
            await session.refresh(history, ['notice_id'])
            await session.commit()
        markup = None
        if settings.ADMIN_WEBAPP_URL:
            markup = app_button(i18n('app-view'), f'notifications/{history.id}')
        text = i18n('app-edited') if count == 1 else i18n('app-edit-count', count=str(count))
        try:
            if history.notice_id is not None:
                try:
                    await bot.edit_message_text(
                        chat_id=history.telegram_id, message_id=history.notice_id, text=text, reply_markup=markup
                    )
                    return
                except TelegramBadRequest as exc:
                    # Only replace a deleted notice. Other failures must not create duplicates.
                    if 'message to edit not found' not in exc.message.lower():
                        raise
            sent = await bot.send_message(
                chat_id=history.telegram_id, text=text, reply_markup=markup
            )
            history.notice_id = sent.message_id
            await session.commit()
        except TelegramAPIError:
            logger.warning('Could not update edit notification %s', history.id)
