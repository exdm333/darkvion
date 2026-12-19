from random import randint

from aiogram.types import InputRichMessage

from .base import BaseCommand, CommandContext, CommandError
from .flag import Flag
from ..ui.user.commands import cmd_help_rich


class HelpCommand(BaseCommand):
    name = 'help'
    description = 'cmd-help-desc'

    async def execute(self, ctx: CommandContext) -> InputRichMessage:
        return cmd_help_rich(
            i18n=ctx.i18n,
            prefix=ctx.prefix,
            commands=list(ctx.registry.commands.values()),
            global_flags=ctx.registry.global_flags
        )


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
