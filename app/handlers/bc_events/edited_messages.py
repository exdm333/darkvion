from aiogram import Bot, Router
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...database.models import Notification
from ...database.repositories import UserRepository, MessageRepository
from ...utils.bc_cache import get_bc_owner
from .notifications import publish, snapshot

edited_messages_router = Router(name='edited_messages_router')


@edited_messages_router.edited_business_message()
async def cmd_edited_messages(
    event: Message, bot: Bot, user_repo: UserRepository,
    message_repo: MessageRepository, i18n: I18nContext
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner or not event.from_user or event.from_user.id != event.chat.id:
        return
    uid = owner['id']
    user = await user_repo.get_user(telegram_id=uid)
    if not user or user.is_blocked:
        return
    matches = await message_repo.incoming(uid, event.chat.id, [event.message_id])
    if not matches:
        return
    message = matches[0]
    before = snapshot(message)
    current = message_repo.extract_message_data(uid, owner.get('first_name'), owner.get('last_name'),
                                                owner.get('username'), event)
    message.sender_data = current['sender_data']
    message.message_text = current['message_text']
    message.message_data = current['message_data']
    message.content_type = current['content_type']
    after = snapshot(message)
    if user.notify_on_edit and before != after:
        await publish(message_repo.session, bot, i18n, [
            Notification(telegram_id=uid, kind='edited', sender=message.sender_data, versions=[before, after])
        ])
