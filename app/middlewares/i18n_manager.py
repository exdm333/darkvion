from aiogram import Bot
from aiogram.types import Update, User
from aiogram_i18n.managers import BaseManager

from ..database.repositories import UserRepository
from ..utils.bc_cache import get_bc_owner


class I18nManager(BaseManager):
    async def get_locale(
        self,
        event: Update,
        event_from_user: User | None = None,
        user_repo: UserRepository = None,
        bot: Bot = None,
        **data
    ) -> str:
        business_event = (
            event.deleted_business_messages
            or event.business_message
            or event.edited_business_message
        )
        if event.business_connection:
            telegram_id = event.business_connection.user.id
        elif business_event:
            owner = await get_bc_owner(
                bot=bot,
                business_connection_id=business_event.business_connection_id
            )
            telegram_id = owner['id'] if owner else None
        else:
            telegram_id = event_from_user.id if event_from_user else None
        if telegram_id is not None and user_repo:
            user_data = await user_repo.get_user(telegram_id=telegram_id)
            if user_data and user_data.language_code:
                return user_data.language_code
        if event_from_user and event_from_user.language_code:
            return event_from_user.language_code
        return self.default_locale

    async def set_locale(
        self,
        locale: str,
        event_from_user: User,
        user_repo: UserRepository = None,
    ) -> None:
        if user_repo and event_from_user:
            await user_repo.update_user(
                event_from_user.id,
                language_code=locale
            )