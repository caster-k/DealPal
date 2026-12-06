from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, model_validator
from urllib.parse import unquote, urlparse


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )
    database_url: str = (
        "postgresql+psycopg://dealpal:dealpal_local@127.0.0.1:55432/dealpal"
    )
    data_mode: Literal["demo", "live"] = "live"
    admin_token: str = ""
    frontend_origin: str = "http://localhost:5173"
    source_config: str = "../docs/sources.json"
    live_search_workers: int = Field(default=10, ge=1, le=10)
    app_env: Literal["development", "production"] = "development"

    @model_validator(mode="after")
    def production_defaults(self):
        if self.app_env == "production":
            if self.data_mode != "live":
                raise ValueError("Production must use DATA_MODE=live")
            database = urlparse(self.database_url)
            if (
                database.scheme != "postgresql+psycopg"
                or not database.hostname
                or not database.username
                or not database.path.strip("/")
            ):
                raise ValueError("Production requires a PostgreSQL database URL")
            password = unquote(database.password or "")
            if not password or password == "dealpal_local" or len(password) < 24:
                raise ValueError("Production requires a strong database password")
            if self.admin_token and len(self.admin_token) < 32:
                raise ValueError("ADMIN_TOKEN must be empty or at least 32 characters")
            origin = urlparse(self.frontend_origin)
            if (
                origin.scheme not in ("https", "http")
                or not origin.hostname
                or origin.username or origin.password
                or origin.path not in ("", "/")
                or origin.query or origin.fragment
                or "*" in self.frontend_origin
                or any(c.isspace() for c in self.frontend_origin)
                or (origin.port is not None and not 1 <= origin.port <= 65535)
            ):
                raise ValueError("Set one explicit FRONTEND_ORIGIN")
            if origin.scheme != "https" and origin.hostname not in (
                "localhost", "127.0.0.1", "::1"
            ):
                raise ValueError("Public production origins require HTTPS")
            self.frontend_origin = self.frontend_origin.rstrip("/")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
