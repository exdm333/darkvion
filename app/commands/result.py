from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InputRichMessage, Message

from .base import CommandContext
from .flag import TO_BOT


async def send_result(ctx: CommandContext, result: str | InputRichMessage) -> Message:
    event = ctx.event
    if isinstance(result, str) and len(result) > 4096:
        result = ctx.i18n('cmd-result-too-long')
        ctx.flags.add(TO_BOT)
    payload = {'rich_message': result} if isinstance(result, InputRichMessage) else {
        'text': result, 'parse_mode': None
    }
    send = ctx.bot.send_rich_message if isinstance(result, InputRichMessage) else ctx.bot.send_message
    if TO_BOT in ctx.flags:
        await send(chat_id=ctx.owner['id'], **payload)
        return event
    try:
        edited = await ctx.bot.edit_message_text(
            business_connection_id=event.business_connection_id,
            chat_id=event.chat.id,
            message_id=event.message_id,
            **payload
        )
        return edited if isinstance(edited, Message) else event
    except (TelegramBadRequest, TelegramForbiddenError):
        await ctx.bot.send_message(chat_id=ctx.owner['id'], text=ctx.i18n('cmd-edit-failed'))
        await send(chat_id=ctx.owner['id'], **payload)
        return event
