import pytest
from redis.exceptions import RedisError

from app.rate_limit import RateLimitExceeded, RateLimiterUnavailable, check_rate_limit


class FakeRedis:
    def __init__(self):
        self.values = {}

    def eval(self, script, key_count, key, window_seconds):
        assert key_count == 1
        self.values[key] = self.values.get(key, 0) + 1
        return self.values[key]


def test_rate_limit_allows_requests_up_to_limit():
    redis = FakeRedis()
    assert check_rate_limit("login", "192.0.2.1:user@example.com", limit=2, window_seconds=60, client=redis) == 1
    assert check_rate_limit("login", "192.0.2.1:user@example.com", limit=2, window_seconds=60, client=redis) == 2


def test_rate_limit_rejects_request_over_limit():
    redis = FakeRedis()
    check_rate_limit("register", "192.0.2.2:user@example.com", limit=1, window_seconds=60, client=redis)
    try:
        check_rate_limit("register", "192.0.2.2:user@example.com", limit=1, window_seconds=60, client=redis)
    except RateLimitExceeded:
        pass
    else:
        raise AssertionError("Expected the second request to be rejected")


def test_rate_limit_hashes_identity_and_separates_scopes():
    redis = FakeRedis()
    check_rate_limit("login", "Person@Example.com", limit=3, window_seconds=60, client=redis)
    check_rate_limit("register", "person@example.com", limit=3, window_seconds=60, client=redis)
    assert len(redis.values) == 2
    assert all("person@example.com" not in key for key in redis.values)


def test_rate_limit_rejects_invalid_configuration():
    try:
        check_rate_limit("login", "", limit=3, window_seconds=60, client=FakeRedis())
    except ValueError:
        pass
    else:
        raise AssertionError("Expected invalid identity to be rejected")


def test_rate_limit_fails_closed_when_redis_is_unavailable():
    class UnavailableRedis:
        def eval(self, *args):
            raise RedisError("connection refused")

    with pytest.raises(RateLimiterUnavailable):
        check_rate_limit("login", "192.0.2.3:user@example.com", limit=5, window_seconds=900, client=UnavailableRedis())


def test_rate_limit_wraps_invalid_redis_client_configuration(monkeypatch):
    import app.rate_limit as rate_limit

    def invalid_client():
        raise ValueError("invalid Redis URL")

    monkeypatch.setattr(rate_limit, "_redis_client", invalid_client)
    with pytest.raises(RateLimiterUnavailable):
        check_rate_limit("login", "192.0.2.4:user@example.com", limit=5, window_seconds=900)
