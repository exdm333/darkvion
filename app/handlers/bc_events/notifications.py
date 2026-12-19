import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram_i18n import I18nContext
from sqlalchemy.ext.asyncio import AsyncSession

from ...core import settings
from ...database.models import Message, Notification
from ...keyboards.inline.user import app_button

logger = logging.getLogger(__name__)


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
