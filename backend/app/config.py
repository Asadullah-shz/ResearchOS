from datetime import datetime, timezone
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "ResearchOS API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./researchos.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    max_upload_bytes: int = 20 * 1024 * 1024
    storage_dir: str = "./storage"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
