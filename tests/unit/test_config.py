from pathlib import Path

import pytest
from pydantic import ValidationError

from documind.core.config import Settings, get_settings


def test_defaults_apply_without_env_or_dotenv() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "DocuMind"
    assert settings.app_env == "local"
    assert settings.log_level == "INFO"


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("log_level", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.app_env == "production"
    assert settings.log_level == "DEBUG"


def test_dotenv_file_is_read(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_ENV=test\nLOG_LEVEL=WARNING\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.app_env == "test"
    assert settings.log_level == "WARNING"


def test_environment_variable_takes_precedence_over_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_ENV=test\n", encoding="utf-8")
    monkeypatch.setenv("APP_ENV", "production")

    settings = Settings(_env_file=env_file)

    assert settings.app_env == "production"


def test_invalid_value_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "staging")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_unrelated_dotenv_entries_are_ignored(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("POSTGRES_USER=documind\nAPP_ENV=test\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.app_env == "test"
    assert not hasattr(settings, "postgres_user")


def test_get_settings_reads_dotenv_in_working_directory(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("APP_NAME=From Dotenv\n", encoding="utf-8")

    assert get_settings().app_name == "From Dotenv"


def test_get_settings_returns_cached_instance() -> None:
    assert get_settings() is get_settings()


def test_database_defaults_target_local_compose_service() -> None:
    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql+asyncpg://documind:documind@127.0.0.1:5432/documind"
    assert settings.db_pool_size == 5
    assert settings.db_max_overflow == 5
    assert settings.db_echo is False


def test_database_url_is_hidden_from_repr() -> None:
    settings = Settings(_env_file=None, database_url="postgresql+asyncpg://u:s3cret@db:5432/app")

    assert "s3cret" not in repr(settings)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://documind:documind@127.0.0.1:5432/documind",
        "postgresql+psycopg://documind:documind@127.0.0.1:5432/documind",
        "sqlite+aiosqlite:///documind.db",
        "not a url",
    ],
)
def test_database_url_must_use_asyncpg(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv("DATABASE_URL", url)

    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(_env_file=None)


def test_invalid_database_url_error_does_not_echo_password(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:s3cret@db:5432/app")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "s3cret" not in str(exc_info.value)


def test_pool_may_use_up_to_the_connection_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_POOL_SIZE", "15")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "5")

    settings = Settings(_env_file=None)

    assert settings.db_pool_size + settings.db_max_overflow == 20


def test_pool_exceeding_the_connection_limit_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_POOL_SIZE", "15")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "6")

    with pytest.raises(ValidationError, match="must not exceed 20"):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DB_POOL_SIZE", "0"),
        ("DB_MAX_OVERFLOW", "-1"),
        ("DB_POOL_TIMEOUT", "0"),
        ("DB_CONNECT_TIMEOUT", "-5"),
    ],
)
def test_out_of_range_pool_settings_are_rejected(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
