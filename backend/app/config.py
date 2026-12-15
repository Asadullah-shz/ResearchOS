from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResearchOS API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./researchos.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    max_upload_bytes: int = 20 * 1024 * 1024
    storage_dir: str = "./storage"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    llm_timeout_seconds: float = 30.0
    llm_max_output_tokens: int = 2500
    auth_secret_key: str = "development-only-change-me"
    auth_token_minutes: int = 60

    @model_validator(mode="after")
    def require_non_default_secret_in_production(self) -> "Settings":
        if self.environment.strip().lower() == "production":
            secret = self.auth_secret_key.strip()
            if secret == "development-only-change-me" or len(secret) < 32:
                raise ValueError(
                    "auth_secret_key must be a unique secret of at least 32 characters in production"
                )
        return self

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
