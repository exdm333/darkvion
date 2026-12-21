import asyncio
import logging
from datetime import datetime, timezone

from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BusinessConnection
from aiogram_i18n import I18nContext
from redis.exceptions import RedisError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from ...database.models import Automation
from ...utils.bc_cache import set_bc_owner, invalidate_bc_owner


logger = logging.getLogger(__name__)
bot_connect_router = Router(name='bot_connect_router')


async def record_connection(session: AsyncSession, event: BusinessConnection, bot_id: int) -> bool:
    # BusinessConnection.date is the establishment time, even on a disable event.
    received = datetime.now(timezone.utc)
    values = dict(connection_id=event.id, enabled=event.is_enabled, updated_at=received,
                  connected_at=event.date, disconnected_at=None if event.is_enabled else received)
    statement = insert(Automation).values(telegram_id=event.user.id, bot_id=bot_id, **values)
    # Ignore duplicate deliveries and late disconnects from an older connection.
    result = await session.execute(statement.on_conflict_do_update(
        constraint='uq_automation_user_bot', set_=values,
        where=(Automation.updated_at <= received) & (
            ((Automation.connection_id == event.id) & (Automation.enabled != event.is_enabled))
            | ((Automation.connection_id != event.id) & (Automation.connected_at <= event.date))
        ),
    ))
    return result.rowcount > 0


@bot_connect_router.business_connection()
async def cmd_business_connection(
    event: BusinessConnection,
    bot: Bot,
    i18n: I18nContext,
    session: AsyncSession,
) -> None:
    try:
        changed = await record_connection(session, event, bot.id)
        await session.commit()
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        changed = True
        await session.rollback()
        logger.warning('Could not save business connection status (%s)', type(exc).__name__)

    try:
        async with asyncio.timeout(2):
            if changed and event.is_enabled:
                await set_bc_owner(bot.id, event.id, {
                    'id': event.user.id,
                    'first_name': event.user.first_name,
                    'last_name': event.user.last_name,
                    'username': event.user.username,
                    'language_code': event.user.language_code,
                })
            else:
                await invalidate_bc_owner(bot.id, event.id)
    except (RedisError, OSError, TimeoutError):
        logger.warning('Could not update business connection cache (enabled=%s)', event.is_enabled)

    if not changed:
        return
    # Telegram supplies a separate destination for the private chat with the owner.
    try:
        await bot.send_message(
            chat_id=event.user_chat_id,
            text=i18n('automation-enabled' if event.is_enabled else 'automation-disabled'),
        )
    except TelegramAPIError as exc:
        logger.warning('Business connection notification failed (enabled=%s, %s): %s',
                       event.is_enabled, type(exc).__name__, exc.message)
