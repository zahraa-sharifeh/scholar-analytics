import os

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SQLITE_URL = "sqlite:///./scholar.db"


def _is_published() -> bool:
    return bool(os.environ.get("CURSOR_APP_ID", "").strip())


def _normalize_database_url(url: str) -> str:
    cleaned = url.strip()
    if not cleaned:
        return _DEFAULT_SQLITE_URL
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("postgresql://") and "+psycopg" not in cleaned and "+asyncpg" not in cleaned:
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    return cleaned


class Settings(BaseSettings):
    app_name: str = "Scholar Analytics API"
    # SQLite needs no server for local development; Grok Apps and Docker Compose supply PostgreSQL.
    database_url: str = _DEFAULT_SQLITE_URL
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    serpapi_api_key: str = ""
    scholar_request_delay: float = Field(default=3.0, ge=0.0, le=5.0)
    # 100 publications per page. The default is high enough to exhaust typical Scholar profiles.
    scholar_max_pages: int = Field(default=50, ge=1, le=100)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_published(self) -> bool:
        return _is_published()

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalize_database_url(value)
        return value

    @model_validator(mode="after")
    def require_database_when_published(self) -> "Settings":
        if self.is_published and self.database_url.startswith("sqlite"):
            raise ValueError(
                "DATABASE_URL is not set: declare the database in cursor-app.json and publish again"
            )
        return self


settings = Settings()
