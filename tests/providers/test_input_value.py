from typing import Any

import pytest
from adaptix.load_error import TypeLoadError

from dature.providers.input_value import InputValueProvider, _quotes_value


class _FakeMediator:
    def __init__(self, handler: Any) -> None:
        self._handler = handler

    def provide_from_next(self) -> Any:
        return self._handler


def _wrap(handler: Any) -> Any:
    return InputValueProvider._wrap_handler(_FakeMediator(handler), None)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ("secret", "could not convert string to float: 'secret'"),
        ("line\nbreak", "bad value: 'line\\nbreak'"),
        (42, "invalid value 42"),
    ],
)
def test_quotes_value_true_when_message_mentions_it(data: object, message: str) -> None:
    assert _quotes_value(ValueError(message), data) is True


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"nested": "text"}, "int() argument must be a string, not 'dict'"),
        ("secret", "Bad string format"),
        ("", "invalid literal for int() with base 10: ''"),
    ],
)
def test_quotes_value_false_when_message_ignores_it(data: object, message: str) -> None:
    assert _quotes_value(ValueError(message), data) is False


def test_wrapper_records_quoted_value() -> None:
    def failing(value: str) -> float:
        msg = f"could not convert string to float: {value!r}"
        raise ValueError(msg)

    with pytest.raises(ValueError, match="could not convert") as exc_info:
        _wrap(failing)("secret")

    assert exc_info.value.input_value == "secret"


def test_wrapper_skips_unquoted_value() -> None:
    def failing(_value: dict[str, str]) -> int:
        msg = "int() argument must be a string, not 'dict'"
        raise TypeError(msg)

    with pytest.raises(TypeError) as exc_info:
        _wrap(failing)({"nested": "text"})

    assert not hasattr(exc_info.value, "input_value")


def test_wrapper_keeps_existing_input_value() -> None:
    def failing(_value: str) -> None:
        exc = ValueError("already marked")
        exc.input_value = "original"
        raise exc

    with pytest.raises(ValueError, match="already marked") as exc_info:
        _wrap(failing)("replacement")

    assert exc_info.value.input_value == "original"


def test_wrapper_passes_adaptix_error_through() -> None:
    def failing(value: object) -> None:
        raise TypeLoadError(float, value)

    with pytest.raises(TypeLoadError) as exc_info:
        _wrap(failing)(1.5)

    assert exc_info.value.input_value == 1.5


def test_wrapper_passes_exception_group_through() -> None:
    def failing(_value: list[float]) -> None:
        msg = "while loading iterable"
        raise ExceptionGroup(msg, [ValueError("bad")])

    with pytest.raises(ExceptionGroup) as exc_info:
        _wrap(failing)(["bad"])

    assert not hasattr(exc_info.value, "input_value")
