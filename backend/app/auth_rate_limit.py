from __future__ import annotations

import hashlib

from redis import Redis

from app.config import settings


WINDOW_SECONDS = 15 * 60
LIMITS = {"login": 10, "register": 5}
_INCR_SCRIPT = """
local count = redis.call("INCR", KEYS[1])
local ttl = redis.call("TTL", KEYS[1])
if ttl < 0 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
    ttl = redis.call("TTL", KEYS[1])
end
return {count, ttl}
"""


class AuthRateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = max(1, retry_after)
        super().__init__("Too many authentication attempts")


class AuthRateLimitUnavailable(Exception):
    pass


_client: Redis | None = None
_client_url: str | None = None


def _get_client(url: str) -> Redis:
    global _client, _client_url
    if _client is None or _client_url != url:
        _client = Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
            health_check_interval=30,
        )
        _client_url = url
    return _client


def enforce_auth_rate_limit(
    client_ip: str,
    action: str,
    redis_client: Redis | None = None,
) -> None:
    """Apply a fixed-window limit using one atomic Redis operation.

    Missing/invalid TTLs are repaired atomically so a malformed legacy key
    cannot lock an address out indefinitely. Only fixed action names and a
    one-way IP digest enter Redis keys; raw IPs and email addresses are never
    persisted in rate-limit keys.
    """
    if action not in LIMITS:
        raise ValueError("Unsupported authentication rate-limit action")

    redis_url = settings.auth_rate_limit_redis_url.strip()
    if not redis_url:
        if settings.environment.strip().lower() == "production":
            raise AuthRateLimitUnavailable("Authentication rate limiting is not configured")
        return

    ip_digest = hashlib.sha256((client_ip or "unknown").encode("utf-8")).hexdigest()[:32]
    key = f"researchos:auth:rate:v1:{action}:{ip_digest}"
    try:
        client = redis_client or _get_client(redis_url)
        count, ttl = client.eval(_INCR_SCRIPT, 1, key, WINDOW_SECONDS)
    except Exception as exc:
        raise AuthRateLimitUnavailable("Authentication rate limiting is temporarily unavailable") from exc

    if int(count) > LIMITS[action]:
        raise AuthRateLimitExceeded(int(ttl))
