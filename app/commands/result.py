from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ..keyboards.inline.user import app_button, business_app_button
from .base import CommandContext
from .flag import TO_BOT


async def send_result(
    ctx: CommandContext, result: str | None, *, success: bool = True
) -> Message | None:
    event = ctx.event
    if isinstance(result, str) and len(result) > 4096:
        result = ctx.i18n('cmd-result-too-long')
        success = False

    command = ctx.registry.get(ctx.name)
    page = command.page if success else None
    payload = {'text': result, 'parse_mode': None}
    notices = []
    if success and not command.private_status and result is not None and TO_BOT not in ctx.flags:
        try:
            if page:
                payload['text'] = 'Darkvion'
                payload['reply_markup'] = await business_app_button(ctx.bot, result, page)
            edited = await ctx.bot.edit_message_text(
                business_connection_id=event.business_connection_id,
                chat_id=event.chat.id,
                message_id=event.message_id,
                **payload
            )
            return edited if isinstance(edited, Message) else event.model_copy(
                update={'text': payload['text'], 'entities': None}
            )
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
    if success and command.private_status and isinstance(result, str):
        notices.append(result)
        result = None
    if page:
        await ctx.bot.send_message(
            chat_id=ctx.owner['id'], text='\n'.join(notices), parse_mode=None,
            reply_markup=app_button(result, page)
        )
        return remaining
    if notices:
        await ctx.bot.send_message(chat_id=ctx.owner['id'], text='\n'.join(notices), parse_mode=None)
    if result is not None:
        await ctx.bot.send_message(chat_id=ctx.owner['id'], **payload)
    return remaining
