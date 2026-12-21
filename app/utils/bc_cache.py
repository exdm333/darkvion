import asyncio
import logging

import orjson
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from redis.exceptions import RedisError

from ..cache import redis

logger = logging.getLogger(__name__)


def bc_owner_key(bot_id: int, business_connection_id: str) -> str:
    return f'business_connection:{bot_id}:{business_connection_id}'


async def set_bc_owner(bot_id: int, business_connection_id: str, owner: dict) -> None:
    await redis.set(bc_owner_key(bot_id, business_connection_id), orjson.dumps(owner), ex=86400)


async def invalidate_bc_owner(bot_id: int, business_connection_id: str) -> None:
    await redis.delete(bc_owner_key(bot_id, business_connection_id))


async def get_bc_owner(bot: Bot, business_connection_id: str) -> dict | None:
    try:
        async with asyncio.timeout(1):
            cached = await redis.get(bc_owner_key(bot.id, business_connection_id))
        if cached:
            owner = orjson.loads(cached)
            if isinstance(owner, dict) and type(owner.get('id')) is int and owner['id'] > 0:
                return owner
    except (RedisError, OSError, TimeoutError, ValueError):
        logger.warning('Business connection cache unavailable')
    try:
        bc = await bot.get_business_connection(business_connection_id)
    except (TelegramAPIError, OSError, TimeoutError) as exc:
        logger.warning('Failed to resolve business connection (%s)', type(exc).__name__)
        return None
    if not bc or not bc.is_enabled or not bc.user:
        return None
    owner = {
        'id': bc.user.id,
        'first_name': bc.user.first_name,
        'last_name': bc.user.last_name,
        'username': bc.user.username,
        'language_code': bc.user.language_code
    }
    try:
        async with asyncio.timeout(1):
            await set_bc_owner(bot.id, business_connection_id, owner)
    except (RedisError, OSError, TimeoutError):
        logger.warning('Could not cache business connection')
    return owner
