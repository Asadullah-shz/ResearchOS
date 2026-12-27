from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResearchOS API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./researchos.db"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]
    max_upload_bytes: int = 20 * 1024 * 1024
    storage_dir: str = "./storage"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: float = 30.0
    llm_max_output_tokens: int = 2500
    auth_secret_key: str = "development-only-change-me"
    auth_token_minutes: int = 60
    auth_rate_limit_redis_url: str = ""

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.environment.strip().lower() != "production":
            return self

        secret = self.auth_secret_key.strip()
        if secret == "development-only-change-me" or len(secret) < 32:
            raise ValueError(
                "auth_secret_key must be a unique secret of at least 32 characters in production"
            )

        database_url = self.database_url.strip().lower()
        if not database_url.startswith(("postgresql://", "postgresql+")):
            raise ValueError(
                "database_url must use PostgreSQL in production; SQLite is development-only"
            )

        if not self.redis_url.strip().lower().startswith(("redis://", "rediss://")):
            raise ValueError("redis_url must use Redis in production")
        if not self.auth_rate_limit_redis_url.strip():
            raise ValueError("auth_rate_limit_redis_url must be configured in production")

        if any(origin.strip() == "*" for origin in self.cors_origins):
            raise ValueError("cors_origins must not contain a wildcard in production")

        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
