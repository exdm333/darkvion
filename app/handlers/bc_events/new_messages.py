from aiogram import Router, Bot
from aiogram.types import Message
from aiogram_i18n import I18nContext

from sqlalchemy.ext.asyncio import AsyncSession

from ...commands.text import apply_modes
from ...core import settings
from ...database.repositories import MessageRepository, SettingRepository
from ...database.models import User
from .self_destruct import process_self_destruct


new_messages_router = Router(name='new_messages_router')


@new_messages_router.business_message()
async def cmd_new_message(
    event: Message,
    bot: Bot,
    session: AsyncSession,
    owner: dict,
    business_user: User,
    setting_repo: SettingRepository,
    i18n: I18nContext,
    message_repo: MessageRepository
) -> None:
    if not event.from_user:
        return
    if (
        event.text and event.chat.type == 'private' and business_user.text_modes
        and event.from_user.id == owner['id'] and not event.from_user.is_bot
        and not event.sender_business_bot and not event.via_bot and not event.forward_origin
    ):
        current = await setting_repo.get_settings()
        if owner['id'] == settings.OWNER_ID or not current or not current.maintenance_mode:
            event = await apply_modes(event, bot, business_user.text_modes, i18n)
    await message_repo.save_message(
        telegram_id=owner['id'],
        owner_firstname=owner.get('first_name'),
        owner_lastname=owner.get('last_name'),
        owner_username=owner.get('username'),
        message=event
    )
    await session.commit()
    await process_self_destruct(bot, owner['id'], event, session, i18n)
