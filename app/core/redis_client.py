from typing import Optional

import redis

from app.core.config import settings

_redis: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


def ping_redis() -> bool:
    try:
        r = get_redis()
        return bool(r.ping())
    except Exception:
        return False
