import json
import math
from datetime import date, datetime, time

from adaptix.load_error import TypeLoadError

# Expected number of time parts in HH:MM:SS format
TIME_PARTS_WITH_SECONDS = 3

# Expected number of time parts in HH:MM format
TIME_PARTS_WITHOUT_SECONDS = 2


def date_from_string(value: str) -> date:
    return date.fromisoformat(value)


def datetime_from_string(value: str) -> datetime:
    return datetime.fromisoformat(value)


def time_from_string(value: str) -> time:
    """Parse ``HH:MM``/``HH:MM:SS``, reporting the whole input on any malformed part.

    The message names *value* rather than the failing piece: error rendering masks the
    field's value by substituting it in the text, so a message quoting only part of it
    (``int()``'s ``'12'`` out of ``'12:xx'``) would leave the rest of the value visible.
    """
    parts = value.split(":")
    try:
        if len(parts) == TIME_PARTS_WITH_SECONDS:
            return time(int(parts[0]), int(parts[1]), int(parts[2]))
        if len(parts) == TIME_PARTS_WITHOUT_SECONDS:
            return time(int(parts[0]), int(parts[1]))
    except ValueError as exc:
        msg = f"Invalid time format: {value!r}"
        raise ValueError(msg) from exc
    msg = f"Invalid time format: {value!r}"
    raise ValueError(msg)


def date_passthrough(value: date) -> date:
    return value


def datetime_passthrough(value: datetime) -> datetime:
    return value


def bytearray_from_string(value: str) -> bytearray:
    return bytearray(value, "utf-8")


def none_from_empty_string(value: str) -> None:
    if value == "":
        return
    raise TypeLoadError(type(None), value)


def optional_from_empty_string(value: str) -> str | None:
    if value == "":
        return None
    return value


def _bool_from_string(value: str) -> bool:
    lower = value.lower().strip()
    if lower in ("true", "1", "yes", "on"):
        return True
    if lower in ("false", "0", "no", "off", ""):
        return False
    raise TypeLoadError(bool, value)


def bool_loader(value: str | bool) -> bool:  # noqa: FBT001
    if isinstance(value, bool):
        return value
    return _bool_from_string(value)


def bytearray_from_json_string(value: str) -> bytearray:
    if value == "":
        return bytearray()

    if value.startswith("["):
        items = json.loads(value)
        if not isinstance(items, list):
            raise TypeLoadError(bytearray, value)
        return bytearray(items)

    return bytearray(value.encode("utf-8"))


def str_from_scalar(value: str | float | bool) -> str:  # noqa: FBT001
    if isinstance(value, str):
        return value
    return str(value)


def int_from_string(value: str | int) -> int:
    if isinstance(value, (bool, float)):
        raise TypeLoadError(int, value)
    if isinstance(value, int):
        return value
    return int(value)


def float_passthrough(value: float) -> float:
    if isinstance(value, (bool, int)):
        raise TypeLoadError(float, value)
    return value


def float_from_string(value: str | float) -> float:
    if isinstance(value, (float, int)):
        return float(value)
    lower = value.strip().lower()
    if lower in {"inf", "+inf"}:
        return math.inf
    if lower == "-inf":
        return -math.inf
    if lower == "nan":
        return math.nan
    return float(value)
