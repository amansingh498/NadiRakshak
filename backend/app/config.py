import secrets
from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "test", "demo", "prod"] = "dev"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/nadirakshak"
    allow_sqlite: bool = False
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    upload_dir: str = "var/uploads"
    auto_seed_demo: bool = False
    rate_limit_enabled: bool = True

    # Auth & Security
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    cookie_secure: bool = True
    max_request_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    google_client_id: str = ""

    @model_validator(mode="after")
    def validate_settings(self) -> "Settings":
        if self.database_url.startswith("sqlite") and not self.allow_sqlite:
            raise ValueError(
                "SQLite is disabled by default. Use PostgreSQL or set ALLOW_SQLITE=true explicitly."
            )
        if self.env == "prod":
            if len(self.jwt_secret_key) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters in prod.")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in prod.")
        elif not self.jwt_secret_key:
            self.jwt_secret_key = secrets.token_urlsafe(32)
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
