from random import randint

from .base import BaseCommand, CommandContext, CommandError
from .flag import Flag
from ..core import settings


class HelpCommand(BaseCommand):
    name = 'help'
    description = 'cmd-help-desc'
    page = 'commands'

    async def execute(self, ctx: CommandContext) -> str:
        if not settings.ADMIN_WEBAPP_URL:
            raise CommandError('app-unavailable')
        return ctx.i18n('app-commands')


class RandomCommand(BaseCommand):
    name = 'rand'
    usage = 'rand 1 100'
    description = 'cmd-rand-desc'
    args_required = True

    async def execute(self, ctx: CommandContext) -> str:
        try:
            low, high = map(int, ctx.args.split())
            if not -10**12 <= low <= high <= 10**12:
                raise ValueError
        except ValueError:
            raise CommandError('cmd-rand-error') from None
        return str(randint(low, high))


class TextCommand(BaseCommand):
    name = 'upper'
    usage = 'upper hello'
    description = 'cmd-upper-desc'
    args_required = True
    lower = Flag('-l', '--lower', 'flag-lower-desc')
    flags = (lower,)

    async def execute(self, ctx: CommandContext) -> str:
        return ctx.args.lower() if self.lower in ctx.flags else ctx.args.upper()
