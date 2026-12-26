from typing import Annotated

from fastapi import Depends, HTTPException, Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.models.user import User

settings = get_settings()
redis = Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1)
COUNT_REQUEST = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], 60) end
return {count, redis.call('TTL', KEYS[1])}
"""


async def _check_limit(key: str, limit: int) -> None:
    try:
        count, ttl = await redis.eval(COUNT_REQUEST, 1, f"cco:rate:v1:{key}")
    except RedisError:
        raise HTTPException(503, "Request limit service unavailable", headers={"Retry-After": "5"}) from None
    if count > limit:
        raise HTTPException(429, "Too many requests", headers={"Retry-After": str(max(1, ttl))})


async def auth_rate_limit(request: Request) -> None:
    address = request.client.host if request.client else "unknown"
    await _check_limit(f"auth:{request.scope['route'].path}:{address}", settings.RATE_LIMIT_PER_MINUTE)


async def analysis_rate_limit(
    request: Request, user: Annotated[User, Depends(get_current_user)],
) -> None:
    await _check_limit(f"analysis:{request.scope['route'].path}:{user.id}", 30)
