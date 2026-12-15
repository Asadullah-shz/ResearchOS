import pytest

from pydantic import ValidationError

from app.config import Settings


def test_production_rejects_default_auth_secret():
    with pytest.raises(ValidationError, match="unique secret in production"):
        Settings(environment="production")


def test_production_accepts_configured_auth_secret():
    settings = Settings(
        environment="production",
        auth_secret_key="a-production-secret-that-is-not-the-default",
    )

    assert settings.environment == "production"


def test_development_keeps_local_default_secret():
    settings = Settings(environment="development")

    assert settings.auth_secret_key == "development-only-change-me"


def test_production_rejects_short_auth_secret():
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(environment="production", auth_secret_key="too-short")


def test_production_rejects_whitespace_auth_secret():
    with pytest.raises(ValidationError, match="at least 32 characters"):
        Settings(environment="production", auth_secret_key=" " * 40)
