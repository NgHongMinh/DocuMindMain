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
