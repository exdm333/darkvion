import asyncio
from contextlib import nullcontext
from typing import Any, Awaitable, Callable
from weakref import WeakValueDictionary

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject, Update
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..core import settings
from ..database.models import Setting, User
from ..database.repositories import MessageRepository, SettingRepository, UserRepository
from ..utils.bc_cache import get_bc_owner


class DIMiddleware(BaseMiddleware):
    def __init__(
        self,
        session_pool: async_sessionmaker[AsyncSession]
    ) -> None:
        self.session_pool = session_pool
        self.chat_locks = WeakValueDictionary()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: dict[str, Any]
    ) -> Any:
        business = event.business_message or event.edited_business_message or event.deleted_business_messages
        # Keep new/edit/delete in polling order without waiting with an open DB connection.
        lock: asyncio.Lock | nullcontext = nullcontext()
        # Outgoing commands such as .type must not stall incoming messages.
        if event.deleted_business_messages or (
            business and business.from_user and business.from_user.id == business.chat.id
        ):
            key = (data['bot'].id, business.business_connection_id, business.chat.id)
            lock = self.chat_locks.setdefault(key, asyncio.Lock())
        async with lock, self.session_pool() as session:
            users = UserRepository(session)
            if business:
                owner = await get_bc_owner(data['bot'], business.business_connection_id)
                if not owner:
                    return
                user = await users.get_user(telegram_id=owner['id'])
                if not user or user.is_blocked:
                    return
                data.update(owner=owner, business_user=user)
            actor = data.get("event_from_user")
            payment = isinstance(event.message, Message) and (
                event.message.successful_payment or event.message.refunded_payment
            )
            if actor and actor.id != settings.OWNER_ID and not payment and (event.message or event.callback_query):
                blocked, maintenance = (await session.execute(select(
                    select(User.is_blocked).where(User.telegram_id == actor.id).scalar_subquery(),
                    select(Setting.maintenance_mode).limit(1).scalar_subquery(),
                ))).one()
                if blocked:
                    if event.callback_query:
                        await event.callback_query.answer("Доступ ограничен")
                    return
                if maintenance:
                    notice = "Идут технические работы. Попробуйте позже."
                    if event.callback_query:
                        await event.callback_query.answer(notice, show_alert=True)
                    elif event.message.chat.type == "private":
                        await event.message.answer(notice)
                    return
            data['session'] = session
            data['user_repo'] = users
            data['message_repo'] = MessageRepository(session)
            data['setting_repo'] = SettingRepository(session)
            result = await handler(event, data)
            if actor and (event.message or event.callback_query):
                await session.execute(update(User).where(
                    User.telegram_id == actor.id).values(last_activity=func.now()))
            await session.commit()
            return result
