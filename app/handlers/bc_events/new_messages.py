from aiogram import Router, Bot
from aiogram.types import Message

from sqlalchemy.ext.asyncio import AsyncSession

from ...database.repositories import MessageRepository
from ...utils.bc_cache import get_bc_owner
from .self_destruct import process_self_destruct

import asyncio


new_messages_router = Router(name='new_messages_router')


@new_messages_router.business_message()
async def cmd_new_message(
    event: Message,
    bot: Bot,
    session: AsyncSession,
    message_repo: MessageRepository
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner:
        return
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