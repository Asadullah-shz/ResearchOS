import pytest

from pydantic import ValidationError

from app.config import Settings
from app.main import app as cors_app


def production_settings(**overrides):
    values = {
        "environment": "production",
        "auth_secret_key": "a-production-secret-that-is-not-the-default",
        "database_url": "postgresql+psycopg://researchos:password@db/researchos",
        "auth_rate_limit_redis_url": "redis://redis:6379/0",
    }
    values.update(overrides)
    return Settings(**values)


def test_production_rejects_default_auth_secret():
    with pytest.raises(ValidationError, match="unique secret.*production"):
        production_settings(auth_secret_key="development-only-change-me")


def test_production_accepts_configured_auth_secret():
    settings = production_settings()
    assert settings.environment == "production"
    assert settings.auth_rate_limit_redis_url == "redis://redis:6379/0"


def test_production_requires_shared_auth_rate_limit_store():
    with pytest.raises(ValidationError, match="auth_rate_limit_redis_url must be configured"):
        production_settings(auth_rate_limit_redis_url="")


def test_development_keeps_local_default_secret():
    settings = Settings(environment="development")
    assert settings.auth_secret_key == "development-only-change-me"


def test_production_rejects_short_auth_secret():
    with pytest.raises(ValidationError, match="at least 32 characters"):
        production_settings(auth_secret_key="too-short")


def test_production_rejects_whitespace_auth_secret():
    with pytest.raises(ValidationError, match="at least 32 characters"):
        production_settings(auth_secret_key=" " * 40)


def test_production_rejects_sqlite_database():
    with pytest.raises(ValidationError, match="must use PostgreSQL"):
        production_settings(database_url="sqlite:///./researchos.db")


def test_production_rejects_wildcard_cors_origin():
    with pytest.raises(ValidationError, match="must not contain a wildcard"):
        production_settings(cors_origins=["https://research.example", "*"])


def test_development_allows_sqlite_and_local_cors():
    settings = Settings(
        environment="development",
        database_url="sqlite:///./researchos.db",
        cors_origins=["*"],
    )
    assert settings.database_url.startswith("sqlite:")


def test_development_cors_defaults_include_vite_fallback_port():
    settings = Settings(environment="development")
    assert "http://localhost:5174" in settings.cors_origins
    assert "http://127.0.0.1:5174" in settings.cors_origins


def test_cors_allows_any_localhost_port_without_allowing_external_origins():
    assert cors_app.is_allowed_origin("http://localhost:5199")
    assert cors_app.is_allowed_origin("http://127.0.0.1:5199")
    assert not cors_app.is_allowed_origin("https://example.com")
