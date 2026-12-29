from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "ChargeWise AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    SECRET_KEY: str = "dev-only-insecure-key-override-in-production-env-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    RESET_TOKEN_EXPIRE_MINUTES: int = 30
    FIREBASE_PROJECT_ID: str = "chargewise-ai"

    DATABASE_URL: str = "sqlite:///./chargewise.db"

    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
    RATE_LIMIT_PER_MINUTE: int = 180

    SCHEDULER_INTERVAL_SECONDS: int = 15
    STALE_DEVICE_MINUTES: int = 5
    ENABLE_BACKGROUND_SCHEDULER: bool = True
    ENABLE_DESKTOP_AUDIO: bool = True

    # SMTP Email settings
    SMTP_ENABLED: bool = False
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@chargewise.local"
    SMTP_USE_TLS: bool = True

    # Telegram Bot settings
    TELEGRAM_ENABLED: bool = False
    TELEGRAM_BOT_TOKEN: str = ""

    # Web Push (VAPID)
    VAPID_PUBLIC_KEY: str = ""
    VAPID_PRIVATE_KEY: str = ""
    VAPID_SUBJECT: str = "mailto:admin@chargewise.local"

    # ML Artifacts
    ML_ARTIFACTS_DIR: str = "app/ml/artifacts"

    # Uploaded Custom Alarm Ringtones
    UPLOADS_DIR: str = "uploads"
    MAX_RINGTONE_BYTES: int = 10 * 1024 * 1024  # 10 MB

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_postgres_url(cls, value: str) -> str:
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @model_validator(mode="after")
    def require_production_secrets_on_vercel(self) -> "Settings":
        if os.getenv("VERCEL") == "1":
            if self.DATABASE_URL.startswith("sqlite"):
                raise ValueError("Set DATABASE_URL to a persistent PostgreSQL database on Vercel.")
            if self.SECRET_KEY == "dev-only-insecure-key-override-in-production-env-32chars":
                raise ValueError("Set a unique SECRET_KEY in the Vercel project environment.")
        return self

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.SMTP_ENABLED and self.SMTP_HOST and self.SMTP_FROM_EMAIL)

    @property
    def telegram_configured(self) -> bool:
        return bool(self.TELEGRAM_ENABLED and self.TELEGRAM_BOT_TOKEN)

    @property
    def web_push_configured(self) -> bool:
        return bool(self.VAPID_PUBLIC_KEY and self.VAPID_PRIVATE_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()
