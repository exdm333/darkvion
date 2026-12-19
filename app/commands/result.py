from aiogram.exceptions import TelegramAPIError
from aiogram.types import InputRichMessage, Message

from .base import CommandContext
from .flag import TO_BOT


async def send_result(
    ctx: CommandContext, result: str | InputRichMessage | None, *, success: bool = True
) -> Message | None:
    event = ctx.event
    if isinstance(result, str) and len(result) > 4096:
        result = ctx.i18n('cmd-result-too-long')
        success = False

    private_status = ctx.registry.get(ctx.name).private_status
    rich = isinstance(result, InputRichMessage)
    payload = {'rich_message': result} if rich else {'text': result, 'parse_mode': None}
    notices = []
    if success and not private_status and result is not None and TO_BOT not in ctx.flags:
        try:
            edited = await ctx.bot.edit_message_text(
                business_connection_id=event.business_connection_id,
                chat_id=event.chat.id,
                message_id=event.message_id,
                **payload
            )
            return edited if isinstance(edited, Message) else event
        except TelegramAPIError:
            notices.append(ctx.i18n('cmd-edit-failed'))

    # Only the outgoing command is disposable, never its reply target.
    try:
        await ctx.bot.delete_business_messages(
            business_connection_id=event.business_connection_id, message_ids=[event.message_id]
        )
        remaining = None
    except TelegramAPIError:
        remaining = event
        notices.append(ctx.i18n('cmd-delete-failed'))

    if success:
        notices.insert(0, ctx.i18n('cmd-success', command=ctx.prefix + ctx.name))
    if success and private_status and isinstance(result, str):
        notices.append(result)
        result = None
    if notices:
        await ctx.bot.send_message(chat_id=ctx.owner['id'], text='\n'.join(notices), parse_mode=None)
    if result is not None:
        send = ctx.bot.send_rich_message if rich else ctx.bot.send_message
        await send(chat_id=ctx.owner['id'], **payload)
    return remaining
