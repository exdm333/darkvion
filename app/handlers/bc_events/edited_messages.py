from aiogram import Bot, Router
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...database.repositories import UserRepository, MessageRepository
from ...utils.bc_cache import get_bc_owner
from ...ui.user.notifications.edit_rich import cmd_edit_rich

from html import escape
from datetime import timezone, timedelta


edited_messages_router = Router(name='edited_messages_router')


@edited_messages_router.edited_business_message()
async def cmd_edited_messages(
    event: Message,
    bot: Bot,
    user_repo: UserRepository,
    message_repo: MessageRepository,
    i18n: I18nContext
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner:
        return
    owner_id = owner['id']
    user_data = await user_repo.get_user(telegram_id=owner_id)
    if user_data.notify_on_edit is False:
        return
    original_message = await message_repo.get_message(owner_id, event.message_id)
    if not original_message:
        return
    sender = original_message.sender_data
    if sender.get('telegram_id') == owner_id:
        return
    sender_telegram_id = sender.get('telegram_id') or ''
    sender_firstname = sender.get('first_name') or ''
    sender_lastname = sender.get('last_name') or ''
    sender_fullname = f'{sender_firstname} {sender_lastname}'.strip() or ''
    sender_username = sender.get('username')
    created_at_local = original_message.created_at.astimezone(timezone(timedelta(hours=3)))
    formatted_date = created_at_local.strftime('%d.%m.%Y %H:%M:%S')
    await _send_notification(
        bot, 
        owner_id, 
        event, 
        original_message,
        sender_telegram_id,
        sender_fullname, 
        sender_username,
        formatted_date,
        i18n
    )


async def _send_notification(
    bot: Bot,
    owner_id: int,
    new_message: Message,
    original_message,
    sender_telegram_id: str,
    sender_fullname: str,
    sender_username: str,
    formatted_date: str,
    i18n: I18nContext
) -> None:
    match new_message.content_type:
        case 'text':
            old_text = original_message.message_text or '*'
            new_text = new_message.text or '*'
            rich_message = cmd_edit_rich(
                i18n,
                telegram_id=str(sender_telegram_id),
                full_name=sender_fullname,
                username=sender_username,
                old_text=old_text,
                new_text=new_text,
                date=formatted_date
            )
            await bot.send_rich_message(
                chat_id=owner_id,
                rich_message=rich_message
            )
    