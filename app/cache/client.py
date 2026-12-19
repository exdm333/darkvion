from redis.asyncio import Redis

from ..core import settings


redis = Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    password=settings.REDIS_PASSWORD.get_secret_value(),
    decode_responses=True,
    encoding='utf-8'
)