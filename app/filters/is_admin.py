from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery

from ..database.repositories import UserRepository


class IsAdminFilter(BaseFilter):
    async def __call__(
        self,
        event: Message | CallbackQuery,
        user_repo: UserRepository
    ) -> bool:
        user = event.from_user
        if not user:
            return False
        user_data = await user_repo.get_user(telegram_id=user.id)
        if not user_data:
            return False
        return user_data.role in ('owner', 'admin')