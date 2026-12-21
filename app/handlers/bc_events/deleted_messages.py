from aiogram import Bot, Router
from aiogram.types import BusinessMessagesDeleted
from aiogram_i18n import I18nContext

from ...database.models import Notification, User
from ...database.repositories import MessageRepository
from .notifications import publish, snapshot

deleted_messages_router = Router(name='deleted_messages_router')


@deleted_messages_router.deleted_business_messages()
async def cmd_deleted_messages(
    event: BusinessMessagesDeleted, bot: Bot, owner: dict, business_user: User,
    message_repo: MessageRepository, i18n: I18nContext
) -> None:
    if not business_user.notify_on_delete:
        return
    uid = owner['id']
    messages = await message_repo.incoming(uid, event.chat.id, event.message_ids)
    await publish(message_repo.session, bot, i18n, [
        Notification(telegram_id=uid, kind='deleted', sender=message.sender_data,
                     versions=[snapshot(message)]) for message in messages
    ])
