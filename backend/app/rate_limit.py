"""Shared Redis-backed throttling for public authentication endpoints.

The Lua script increments a fixed-window counter and installs its TTL atomically,
so multiple API workers share one limit without process-local state.
"""
from __future__ import annotations

import hashlib
from functools import lru_cache

from redis import Redis
from redis.exceptions import RedisError

from app.config import settings

_WINDOW_COUNTER = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class RateLimitExceeded(Exception):
    """Raised when an identity exceeds its configured fixed-window limit."""


class RateLimiterUnavailable(Exception):
    """Raised when the shared rate-limit store cannot be reached."""


@lru_cache(maxsize=1)
def _redis_client() -> Redis:
    return Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=1.5,
        socket_timeout=1.5,
        health_check_interval=30,
        decode_responses=True,
    )


def _key(scope: str, identity: str) -> str:
    digest = hashlib.sha256(identity.strip().lower().encode("utf-8")).hexdigest()
    return f"researchos:rate-limit:{scope}:{digest}"


def check_rate_limit(
    scope: str,
    identity: str,
    *,
    limit: int,
    window_seconds: int,
    client: Redis | None = None,
) -> int:
    """Return the current request count or raise a typed limit/store error."""
    if not scope or not identity or limit < 1 or window_seconds < 1:
        raise ValueError("scope, identity, limit, and window must be valid")
    try:
        redis_client = client or _redis_client()
        count = int(redis_client.eval(_WINDOW_COUNTER, 1, _key(scope, identity), window_seconds))
    except (RedisError, ValueError, TypeError) as exc:
        raise RateLimiterUnavailable("Shared authentication rate limiter is unavailable") from exc
    if count > limit:
        raise RateLimitExceeded(f"Rate limit exceeded for {scope}")
    return count
