from aiogram import Bot, Router
from aiogram.types import BusinessMessagesDeleted
from aiogram_i18n import I18nContext

from ...database.models import Notification
from ...database.repositories import UserRepository, MessageRepository
from ...utils.bc_cache import get_bc_owner
from .notifications import publish, snapshot

deleted_messages_router = Router(name='deleted_messages_router')


@deleted_messages_router.deleted_business_messages()
async def cmd_deleted_messages(
    event: BusinessMessagesDeleted, bot: Bot, user_repo: UserRepository,
    message_repo: MessageRepository, i18n: I18nContext
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner:
        return
    uid = owner['id']
    user = await user_repo.get_user(telegram_id=uid)
    if not user or user.is_blocked or not user.notify_on_delete:
        return
    messages = await message_repo.incoming(uid, event.chat.id, event.message_ids)
    await publish(message_repo.session, bot, i18n, [
        Notification(telegram_id=uid, kind='deleted', sender=message.sender_data,
                     versions=[snapshot(message)]) for message in messages
    ])
