from aiogram.filters import BaseFilter
from aiogram.types import Message

from ..commands import CommandRegistry
from ..core import settings
from ..database.repositories import SettingRepository
from ..database.models import User


class IsDotCommandFilter(BaseFilter):
    async def __call__(
        self,
        event: Message,
        owner: dict,
        command_registry: CommandRegistry,
        business_user: User,
        setting_repo: SettingRepository
    ) -> bool | dict:
        if (
            not event.text or not event.business_connection_id or event.chat.type != 'private'
            or not event.from_user or event.from_user.is_bot or event.sender_business_bot
            or event.forward_origin or event.via_bot
        ):
            return False
        if event.from_user.id != owner['id'] or business_user.is_blocked:
            return False
        parsed = command_registry.parser.parse(event.text, business_user.command_prefix)
        if not parsed or not command_registry.get(parsed.name):
            return False
        if owner['id'] != settings.OWNER_ID:
            current = await setting_repo.get_settings()
            if current and current.maintenance_mode:
                return False
        return {'parsed': parsed}
