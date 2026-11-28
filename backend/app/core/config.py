"""Environment-backed application settings."""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Smart Attendance"
    environment: str = "development"
    database_url: str = "sqlite:///./attendance.db"
    secret_key: SecretStr = SecretStr("")
    embedding_key: SecretStr = SecretStr("")
    access_token_minutes: int = Field(default=30, ge=1, le=1440)
    recognition_threshold: float = Field(default=0.45, ge=0, le=1)
    attendance_late_minutes: int = Field(default=10, ge=0, le=240)
    duplicate_cooldown_seconds: int = Field(default=30, ge=0, le=3600)
    max_frame_width: int = Field(default=640, ge=160, le=1920)
    frame_skip: int = Field(default=2, ge=0, le=60)
    store_raw_images: bool = False
    retention_days: int = Field(default=365, ge=1, le=3650)
    auth_rate_limit: int = Field(default=10, ge=1)
    recognition_rate_limit: int = Field(default=600, ge=1)
    cors_origins: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings for the current process."""
    return Settings()
