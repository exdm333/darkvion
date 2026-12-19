from aiogram import Router, Bot
from aiogram.types import Message
from aiogram_i18n import I18nContext

from sqlalchemy.ext.asyncio import AsyncSession

from ...commands.text import apply_modes
from ...core import settings
from ...database.repositories import MessageRepository, UserRepository, SettingRepository
from ...utils.bc_cache import get_bc_owner
from .self_destruct import process_self_destruct

import asyncio


new_messages_router = Router(name='new_messages_router')


@new_messages_router.business_message()
async def cmd_new_message(
    event: Message,
    bot: Bot,
    session: AsyncSession,
    user_repo: UserRepository,
    setting_repo: SettingRepository,
    i18n: I18nContext,
    message_repo: MessageRepository
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner:
        return
    if (
        event.text and event.chat.type == 'private' and event.from_user
        and event.from_user.id == owner['id'] and not event.from_user.is_bot
        and not event.sender_business_bot and not event.via_bot and not event.forward_origin
    ):
        user = await user_repo.get_user(telegram_id=owner['id'])
        if user and user.text_modes and not user.is_blocked:
            current = await setting_repo.get_settings()
            if owner['id'] == settings.OWNER_ID or not current or not current.maintenance_mode:
                event = await apply_modes(event, bot, user.text_modes, i18n)
    await message_repo.save_message(
        telegram_id=owner['id'],
        owner_firstname=owner['first_name'],
        owner_lastname=owner['last_name'],
        owner_username=owner['username'],
        message=event
    )
    await session.commit()
    background_tasks: set[asyncio.Task] = set()
    task = asyncio.create_task(
        process_self_destruct(
            bot=bot,
            owner_id=owner['id'],
            message=event
        )
    )
    background_tasks.add(task)
    task.add_done_callback(background_tasks.discard)