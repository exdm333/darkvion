from aiogram import BaseMiddleware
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
            data['session'] = session
            data['user_repo'] = UserRepository(session)
            data['message_repo'] = MessageRepository(session)
            data['setting_repo'] = SettingRepository(session)
            result = await handler(event, data)
            await session.commit()
            return result