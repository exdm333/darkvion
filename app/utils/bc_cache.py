from aiogram import Bot

from ..cache import redis

import orjson
import logging


logger = logging.getLogger(__name__)


def bc_owner_key(
    business_connection_id: str
) -> str:
    return f'business_connection:{business_connection_id}'

async def set_bc_owner(
    business_connection_id: str,
    owner: dict
) -> None:
    await redis.set(
        name=bc_owner_key(business_connection_id),
        value=orjson.dumps(owner),
        ex=86400
    )

async def invalidate_bc_owner(
    business_connection_id: str
) -> None:
    await redis.delete(bc_owner_key(business_connection_id))

async def get_bc_owner(
    bot: Bot,
    business_connection_id: str
) -> dict | None:
    key = bc_owner_key(business_connection_id)
    cached = await redis.get(key)
    if cached:
        return orjson.loads(cached)
    try:
        bc = await bot.get_business_connection(business_connection_id)
    except Exception as e:
        logger.error(f'Failed to resolve business connection: {e}')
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
    await redis.set(
        name=key,
        value=orjson.dumps(owner),
        ex=86400
    )
    return owner

async def set_maintenance_cache(mode: bool):
    await redis.set(
        name='bot:maintenance_mode',
        value='1' if mode else '0',
        ex=3600
    )

async def get_maintenance_cache() -> bool | None:
    cached = await redis.get('bot:maintenance_mode')
    if cached is None:
        return None
    return cached == '1'