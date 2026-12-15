from collections.abc import Callable

import pytest

from .config import Settings


def test_reads_the_secret(secrets: Callable[..., None]) -> None:
    secrets("myapp/settings", greeting="hi")

    assert Settings().greeting == "hi"


def test_next_test_sees_its_own_value(secrets: Callable[..., None]) -> None:
    secrets("myapp/settings", greeting="bye")

    assert Settings().greeting == "bye"


def test_env_overrides_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DEBUG", "true")

    assert Settings().debug is True


def test_explicit_args_still_load_every_source() -> None:
    # Settings(greeting=...) calls the loader anyway, so the mock matters.
    assert Settings(greeting="mocked").debug is False
