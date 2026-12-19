from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aiogram import Bot
from aiogram.types import InputRichMessage, Message
from aiogram_i18n import I18nContext

from .flag import Flag

if TYPE_CHECKING:
    from .registry import CommandRegistry


class CommandError(Exception):
    def __init__(self, key: str, **kwargs: str) -> None:
        self.key = key
        self.kwargs = kwargs
        super().__init__(key)


@dataclass
class CommandContext:
    event: Message
    bot: Bot
    i18n: I18nContext
    owner: dict
    registry: 'CommandRegistry'
    name: str
    prefix: str
    flags: set[Flag] = field(default_factory=set)
    args: str = ''


class BaseCommand:
    name: str
    description: str
    usage: str = ''
    args_required: bool = False
    flags: tuple[Flag, ...] = ()

    async def execute(self, ctx: CommandContext) -> str | InputRichMessage | None:
        raise NotImplementedError
