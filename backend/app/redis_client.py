import logging
from redis.asyncio import Redis
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
_client: Redis | None = None


async def get_redis() -> Redis:
    global _client
    if _client is None:
        _client = Redis.from_url(settings.redis_url, decode_responses=True,
                                 socket_connect_timeout=1.5, socket_timeout=1.5)
    return _client


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
