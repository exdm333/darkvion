from aiogram import Bot, Router, F
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...commands import (
    CommandContext, CommandError, CommandRegistry,
    ParsedCommand, UnknownFlagError, send_result
)
from ...filters.is_dot_command import IsDotCommandFilter

from html import escape


async def cmd_dot_command(
    event: Message,
    bot: Bot,
    i18n: I18nContext,
    owner: dict,
    parsed: ParsedCommand,
    command_registry: CommandRegistry
) -> None:
    parser = command_registry.parser
    ctx = CommandContext(
        event=event,
        bot=bot,
        i18n=i18n,
        owner=owner,
        registry=command_registry,
        name=parsed.name
    )
    command = command_registry.get(parsed.name)
    if command is None:
        ctx.flags, _ = parser.extract_flags(parsed.rest, command_registry.global_flags, strict=False)
        await send_result(ctx, i18n(
            'cmd-not-found',
            prefix=parser.prefix,
            name=escape(parsed.name)
        ))
        return
    try:
        ctx.flags, ctx.args = parser.extract_flags(parsed.rest, command_registry.flags_for(command))
    except UnknownFlagError as e:
        await send_result(ctx, i18n(
            'cmd-unknown-flag',
            prefix=parser.prefix,
            name=command.name,
            flag=escape(e.flag)
        ))
        return
    if command.args_required and not ctx.args:
        await send_result(ctx, i18n(
            'cmd-args-required',
            prefix=parser.prefix,
            name=command.name,
            usage=escape(parser.prefix + (command.usage or command.name))
        ))
        return
    try:
        result = await command.execute(ctx)
    except CommandError as e:
        result = i18n(e.key, **e.kwargs)
    await send_result(ctx, result)


def get_commands_router() -> Router:
    router = Router(name='commands_router')
    router.business_message.register(
        cmd_dot_command,
        F.text,
        IsDotCommandFilter()
    )
    return router