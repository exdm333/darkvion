from aiogram import Bot, Router, F
from aiogram.types import Message
from aiogram_i18n import I18nContext

from ...commands import (
    CommandContext, CommandError, CommandRegistry,
    ParsedCommand, UnknownFlagError, TO_BOT, send_result
)
from ...database.repositories import MessageRepository
from ...filters.is_dot_command import IsDotCommandFilter


async def cmd_dot_command(
    event: Message,
    bot: Bot,
    i18n: I18nContext,
    owner: dict,
    parsed: ParsedCommand,
    command_registry: CommandRegistry,
    message_repo: MessageRepository
) -> None:
    command = command_registry.get(parsed.name)
    ctx = CommandContext(
        event=event,
        bot=bot,
        i18n=i18n,
        owner=owner,
        registry=command_registry,
        name=parsed.name,
        prefix=parsed.prefix
    )
    try:
        ctx.flags, ctx.args = command_registry.parser.extract_flags(
            parsed.rest, command_registry.flags_for(command)
        )
        if command.args_required and not ctx.args:
            raise CommandError('cmd-args-required', usage=parsed.prefix + (command.usage or command.name))
        result = await command.execute(ctx)
    except UnknownFlagError as e:
        ctx.flags.add(TO_BOT)
        result = i18n('cmd-unknown-flag', flag=e.flag)
    except CommandError as e:
        ctx.flags.add(TO_BOT)
        result = i18n(e.key, **e.kwargs)

    # This router consumes the update before new_messages_router.
    message = event if result is None else await send_result(ctx, result)
    await message_repo.save_message(
        telegram_id=owner['id'],
        owner_firstname=owner.get('first_name'),
        owner_lastname=owner.get('last_name'),
        owner_username=owner.get('username'),
        message=message
    )


def get_commands_router() -> Router:
    router = Router(name='commands_router')
    router.business_message.register(
        cmd_dot_command,
        F.text,
        IsDotCommandFilter()
    )
    return router
