import logging

from aiogram import Bot
from aiogram.types import Message
from aiogram_i18n import I18nContext
from sqlalchemy.ext.asyncio import AsyncSession

from ...database.models import Notification
from .notifications import publish

logger = logging.getLogger(__name__)
LIMIT = 20 * 1024 * 1024


async def process_self_destruct(
    bot: Bot, owner_id: int, message: Message, session: AsyncSession, i18n: I18nContext
) -> None:
    reply = message.reply_to_message
    if not reply or not reply.has_protected_content or not reply.from_user:
        return
    if not message.from_user or message.from_user.id != owner_id or reply.chat.id != message.chat.id:
        return
    if not (reply.photo or reply.video):
        return
    attachment = reply.photo[-1] if reply.photo else reply.video
    try:
        file = await bot.get_file(attachment.file_id)
        if not file.file_path or (file.file_size or 0) > LIMIT:
            return
        stream = await bot.download_file(file.file_path)
        if not stream or not 0 < len(stream.getbuffer()) <= LIMIT:
            return
    except Exception:
        logger.warning('Could not save media for message %s', reply.message_id)
        return
    author = reply.from_user
    await publish(session, bot, i18n, [
        Notification(
            telegram_id=owner_id, kind='saved', media=stream.getvalue(),
            sender={'telegram_id': author.id, 'first_name': author.first_name,
                    'last_name': author.last_name, 'username': author.username},
            versions=[{'type': 'photo' if reply.photo else 'video', 'text': reply.caption,
                       'data': {'sent_at': reply.date.isoformat()}}]
        )
    ])
