from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]


class Settings(BaseSettings):
    """Dashboard API configuration. No secrets. Reads env ``DASHBOARD_API_*``."""

    model_config = SettingsConfigDict(
        env_prefix="DASHBOARD_API_",
        extra="ignore",
        env_file=None,  # no `.env` is read in M1
    )

    app_name: str = "CORTEXX Dashboard API"
    version: str = "0.1.0"
    environment: str = "development"
    offline: bool = True
    cors_origins: list[str] = _DEFAULT_CORS_ORIGINS


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings factory (overridable in tests via dependency override)."""
    return Settings()
