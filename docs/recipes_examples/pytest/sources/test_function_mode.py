import pytest

from dature.errors import DatureConfigError, FieldLoadError

from .config import DbConfig, dsn, load_db_config


def test_loads_from_secret() -> None:
    assert load_db_config() == DbConfig(host="db.test", port=5432)


def test_env_overrides_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DB_PORT", "6432")

    assert load_db_config().port == 6432


def test_invalid_value_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DB_PORT", "not-a-port")

    with pytest.raises(DatureConfigError) as exc_info:
        load_db_config()

    [error] = exc_info.value.exceptions
    assert isinstance(error, FieldLoadError)
    assert error.field_path == ["port"]


def test_code_that_takes_a_config_needs_no_loading() -> None:
    assert dsn(DbConfig(host="x", port=1)) == "postgresql://x:1/app"
