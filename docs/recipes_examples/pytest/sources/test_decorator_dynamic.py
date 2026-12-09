import time
from collections.abc import Callable

from .config import Flags


def wait_until(predicate: Callable[[], bool], timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < deadline, "reload did not happen"
        time.sleep(0.05)


def test_flag_follows_reload(secrets: Callable[..., None]) -> None:
    assert Flags().beta is False

    secrets("myapp/flags", beta=True)

    wait_until(lambda: Flags().beta)

    assert Flags().beta is True
