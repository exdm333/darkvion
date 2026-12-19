from aiogram import BaseMiddleware
from sqlalchemy import update, func, select

from ..database.models import User
from ..core import settings
from aiogram.types import TelegramObject

from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from ..database.repositories import (
    UserRepository, MessageRepository, SettingRepository
)
from typing import Callable, Awaitable, Any


class DIMiddleware(BaseMiddleware):
    def __init__(
        self,
        session_pool: async_sessionmaker[AsyncSession]
    ) -> None:
        self.session_pool = session_pool

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any]
    ) -> Any:
        async with self.session_pool() as session:
            actor = data.get("event_from_user")
            if actor and (event.message or event.callback_query):
                blocked = await session.scalar(select(User.is_blocked).where(User.telegram_id == actor.id))
                if blocked and actor.id != settings.OWNER_ID:
                    if event.callback_query:
                        await event.callback_query.answer("Доступ ограничен")
                    return
            data['session'] = session
            data['user_repo'] = UserRepository(session)
            data['message_repo'] = MessageRepository(session)
            data['setting_repo'] = SettingRepository(session)
            result = await handler(event, data)
            if actor and (event.message or event.callback_query):
                await session.execute(update(User).where(
                    User.telegram_id == actor.id).values(last_activity=func.now()))
            await session.commit()
            return result