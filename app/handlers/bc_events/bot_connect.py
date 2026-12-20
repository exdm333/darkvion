import asyncio
import logging

from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BusinessConnection
from aiogram_i18n import I18nContext
from redis.exceptions import RedisError

from ...utils.bc_cache import set_bc_owner, invalidate_bc_owner


logger = logging.getLogger(__name__)
bot_connect_router = Router(name='bot_connect_router')


@bot_connect_router.business_connection()
async def cmd_business_connection(
    event: BusinessConnection,
    bot: Bot,
    i18n: I18nContext,
) -> None:
    try:
        async with asyncio.timeout(2):
            if event.is_enabled:
                await set_bc_owner(event.id, {
                    'id': event.user.id,
                    'first_name': event.user.first_name,
                    'last_name': event.user.last_name,
                    'username': event.user.username,
                    'language_code': event.user.language_code,
                })
            else:
                await invalidate_bc_owner(event.id)
    except (RedisError, OSError, TimeoutError):
        logger.warning('Could not update business connection cache (enabled=%s)', event.is_enabled)

    # Telegram supplies a separate destination for the private chat with the owner.
    try:
        await bot.send_message(
            chat_id=event.user_chat_id,
            text=i18n('automation-enabled' if event.is_enabled else 'automation-disabled'),
        )
    except TelegramAPIError as exc:
        logger.warning('Business connection notification failed (enabled=%s, %s): %s',
                       event.is_enabled, type(exc).__name__, exc.message)
