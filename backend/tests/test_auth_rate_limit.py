import hashlib

import pytest

from app import auth_rate_limit


class FakeRedis:
    def __init__(self, failure=None):
        self.calls = []
        self.counts = {}
        self.ttls = {}
        self.failure = failure

    def eval(self, script, key_count, key, window):
        if self.failure:
            raise self.failure
        self.calls.append((script, key_count, key, window))
        self.counts[key] = self.counts.get(key, 0) + 1
        ttl = self.ttls.get(key, window)
        if ttl < 0:
            # Mirror the Lua script's EXPIRE + TTL repair behavior.
            self.ttls[key] = window
            ttl = window
        return [self.counts[key], ttl]


def test_login_limit_is_atomic_and_returns_retry_after(monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(auth_rate_limit.settings, "auth_rate_limit_redis_url", "redis://test/0")

    for _ in range(auth_rate_limit.LIMITS["login"]):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login", redis)

    with pytest.raises(auth_rate_limit.AuthRateLimitExceeded) as error:
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login", redis)

    assert error.value.retry_after == auth_rate_limit.WINDOW_SECONDS
    assert len(redis.calls) == auth_rate_limit.LIMITS["login"] + 1
    assert redis.calls[0][1] == 1
    assert redis.calls[0][3] == auth_rate_limit.WINDOW_SECONDS


def test_register_limit_and_client_action_keys_are_isolated(monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(auth_rate_limit.settings, "auth_rate_limit_redis_url", "redis://test/0")

    for _ in range(auth_rate_limit.LIMITS["register"]):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "register", redis)

    with pytest.raises(auth_rate_limit.AuthRateLimitExceeded):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "register", redis)

    auth_rate_limit.enforce_auth_rate_limit("192.0.2.11", "register", redis)
    auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login", redis)

    keys = [call[2] for call in redis.calls]
    assert len(set(keys)) == 3
    assert all("192.0.2." not in key for key in keys)
    assert all("@" not in key for key in keys)


def test_existing_rate_limit_key_without_ttl_gets_expiring_window(monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(auth_rate_limit.settings, "auth_rate_limit_redis_url", "redis://test/0")
    ip_digest = hashlib.sha256(b"192.0.2.10").hexdigest()[:32]
    key = "researchos:auth:rate:v1:login:" + ip_digest
    redis.counts[key] = 3
    redis.ttls[key] = -1

    auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login", redis)

    script = redis.calls[0][0]
    assert "if ttl < 0 then" in script
    assert redis.ttls[key] == auth_rate_limit.WINDOW_SECONDS


def test_missing_redis_is_disabled_only_outside_production(monkeypatch):
    monkeypatch.setattr(auth_rate_limit.settings, "auth_rate_limit_redis_url", "")
    monkeypatch.setattr(auth_rate_limit.settings, "environment", "development")
    auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login")

    monkeypatch.setattr(auth_rate_limit.settings, "environment", "production")
    with pytest.raises(auth_rate_limit.AuthRateLimitUnavailable):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login")


def test_redis_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(auth_rate_limit.settings, "auth_rate_limit_redis_url", "redis://test/0")
    redis = FakeRedis(failure=OSError("connection refused"))

    with pytest.raises(auth_rate_limit.AuthRateLimitUnavailable):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "login", redis)


def test_unknown_action_is_rejected():
    with pytest.raises(ValueError, match="Unsupported"):
        auth_rate_limit.enforce_auth_rate_limit("192.0.2.10", "password-reset", FakeRedis())
