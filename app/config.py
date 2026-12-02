from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./helpdesk.sqlite3"
    signing_key: SecretStr
    environment: Literal["local", "hardened"] = "hardened"
    issuer: str = "owasp-api-security-lab"
    audience: str = "helpdesk-api"
    access_seconds: int = Field(default=300, ge=30, le=900)
    refresh_seconds: int = Field(default=28800, ge=300, le=86400)
    body_limit: int = Field(default=16384, ge=1024, le=1048576)
    requests_per_minute: int = Field(default=120, ge=1)
    auth_per_minute: int = Field(default=10, ge=1)
    writes_per_minute: int = Field(default=30, ge=1)
    cors_origins: list[str] = []

    @field_validator("signing_key")
    @classmethod
    def validate_key(cls, key):
        value = key.get_secret_value()
        if len(value.encode()) < 32 or len(set(value)) < 12:
            raise ValueError("Supply a randomly generated signing key")
        return key

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins):
        from urllib.parse import urlsplit

        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
            ):
                raise ValueError("Use explicit HTTP or HTTPS origins")
        return origins


def sqlite_file(path: Path) -> str:
    return f"sqlite:///{path.resolve().as_posix()}"
