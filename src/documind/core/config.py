from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

type AppEnv = Literal["local", "test", "production"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

REQUIRED_DB_DRIVER = "postgresql+asyncpg"
MAX_POOL_CONNECTIONS = 20


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "DocuMind"
    app_env: AppEnv = "local"
    log_level: LogLevel = "INFO"

    database_url: str = Field(
        default="postgresql+asyncpg://documind:documind@127.0.0.1:5432/documind",
        repr=False,
    )
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=5, ge=0)
    db_pool_timeout: float = Field(default=10.0, gt=0)
    db_connect_timeout: float = Field(default=5.0, gt=0)
    db_echo: bool = False

    @field_validator("database_url")
    @classmethod
    def require_asyncpg_driver(cls, value: str) -> str:
        try:
            url = make_url(value)
        except ArgumentError as exc:
            raise ValueError("DATABASE_URL is not a valid database URL") from exc
        if url.drivername != REQUIRED_DB_DRIVER:
            raise ValueError(f"DATABASE_URL must use the '{REQUIRED_DB_DRIVER}' driver")
        return value

    @model_validator(mode="after")
    def limit_pool_connections(self) -> Self:
        total = self.db_pool_size + self.db_max_overflow
        if total > MAX_POOL_CONNECTIONS:
            raise ValueError(
                f"DB_POOL_SIZE + DB_MAX_OVERFLOW is {total}; "
                f"it must not exceed {MAX_POOL_CONNECTIONS}"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
