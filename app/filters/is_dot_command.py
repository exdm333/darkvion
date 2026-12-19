from aiogram import Bot
from aiogram.filters import BaseFilter
from aiogram.types import Message

from ..commands import CommandRegistry
from ..core import settings
from ..database.repositories import SettingRepository, UserRepository
from ..utils.bc_cache import get_bc_owner


class IsDotCommandFilter(BaseFilter):
    async def __call__(
        self,
        event: Message,
        bot: Bot,
        command_registry: CommandRegistry,
        user_repo: UserRepository,
        setting_repo: SettingRepository
    ) -> bool | dict:
        if (
            not event.text or not event.business_connection_id or event.chat.type != 'private'
            or not event.from_user or event.from_user.is_bot or event.sender_business_bot
            or event.forward_origin or event.via_bot
        ):
            return False
        owner = await get_bc_owner(bot, event.business_connection_id)
        if not owner or event.from_user.id != owner['id']:
            return False
        user = await user_repo.get_user(telegram_id=owner['id'])
        if not user or user.is_blocked:
            return False
        parsed = command_registry.parser.parse(event.text, user.command_prefix)
        if not parsed or not command_registry.get(parsed.name):
            return False
        if owner['id'] != settings.OWNER_ID:
            current = await setting_repo.get_settings()
            if current and current.maintenance_mode:
                return False
        return {'owner': owner, 'parsed': parsed}
