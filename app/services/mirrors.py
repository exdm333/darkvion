"""Public mirror workers. Only the main bot receives payment updates."""
import asyncio
import base64
import hashlib
import logging
from contextvars import ContextVar
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramConflictError, TelegramRetryAfter, TelegramUnauthorizedError
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select, update

from ..core import settings
from ..database.models import Mirror, User
from ..database.session import async_session

logger = logging.getLogger(__name__)
current_bot = ContextVar("mirror_bot", default=None)


def cipher():
    key = settings.MIRROR_KEY or settings.BOT_TOKEN
    digest = hashlib.sha256(b"darkvion:mirrors:v1:" + key.get_secret_value().encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def decrypt(value):
    return cipher().decrypt(value).decode()


async def heartbeat(row_id, state):
    async with async_session.begin() as session:
        await session.execute(update(Mirror).where(Mirror.id == row_id, Mirror.enabled).values(
            state=state, heartbeat=datetime.now(timezone.utc)))


async def poll(dp, mirror, default):
    from ..utils import set_commands

    try:
        token = decrypt(mirror.encrypted)
    except InvalidToken:
        await heartbeat(mirror.id, "invalid")
        return
    current_bot.set(mirror.bot_id)
    async with Bot(token, default=default) as bot:
        offset = None
        configured = False
        while True:
            try:
                if not configured:
                    if (await bot.get_webhook_info()).url:
                        await heartbeat(mirror.id, "conflict")
                        return
                    await set_commands(bot)
                    configured = True
                    await heartbeat(mirror.id, "online")
                updates = await bot.get_updates(offset=offset, timeout=20, request_timeout=35,
                    allowed_updates=["message", "business_connection", "business_message",
                                     "edited_business_message", "deleted_business_messages"])
                await heartbeat(mirror.id, "online")
                for event in updates:
                    message = event.message
                    if not (event.pre_checkout_query or (message and (
                            message.successful_payment or message.refunded_payment
                            or (message.text or "").split("@")[0] == "/admin"))):
                        try:
                            await dp.feed_update(bot, event)
                        except Exception:
                            logger.warning("Mirror %s failed update %s", mirror.bot_id, event.update_id)
                    offset = event.update_id + 1
            except (TelegramConflictError, TelegramUnauthorizedError) as exc:
                await heartbeat(mirror.id, "conflict" if isinstance(exc, TelegramConflictError) else "invalid")
                return
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 1)
            except Exception:
                await heartbeat(mirror.id, "retry")
                await asyncio.sleep(10)


async def manage_workers(dp, default):
    workers = {}
    try:
        while True:
            try:
                async with async_session() as session:
                    rows = await session.scalars(select(Mirror).join(User, Mirror.owner == User.telegram_id)
                        .where(Mirror.enabled, ~User.is_blocked, Mirror.state.not_in(["invalid", "conflict"])))
                    wanted = {row.id: row for row in rows}
                for key, task in list(workers.items()):
                    if key not in wanted or task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
                        del workers[key]
                for key, row in wanted.items():
                    if key not in workers:
                        workers[key] = asyncio.create_task(poll(dp, row, default))
            except Exception as exc:
                logger.warning("Mirror synchronization failed (%s)", type(exc).__name__)
            await asyncio.sleep(5)
    finally:
        for task in workers.values():
            task.cancel()
        await asyncio.gather(*workers.values(), return_exceptions=True)
