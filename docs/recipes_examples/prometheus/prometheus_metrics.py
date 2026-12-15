import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from prometheus_client import CollectorRegistry, Counter, Gauge

import dature
from dature import FileWatchTrigger

registry = CollectorRegistry()
reloads = Counter(
    "config_reloads_total",
    "Config reloads by result",
    ["status"],
    registry=registry,
)
last_reload = Gauge(
    "config_last_reload_timestamp_seconds",
    "Unix timestamp of the last successful reload",
    registry=registry,
)
reloaded = threading.Event()
failed = threading.Event()


def on_reload(_config: "AppConfig") -> None:
    reloads.labels("ok").inc()
    last_reload.set_to_current_time()
    reloaded.set()  # only needed to wait in this check


def on_error(_error: Exception) -> None:
    reloads.labels("error").inc()
    failed.set()  # only needed to wait in this check


with tempfile.TemporaryDirectory() as tmp_dir:
    config_file = Path(tmp_dir) / "config.json"
    config_file.write_text('{"workers": 2}')

    @dature.load(
        dature.JsonSource(file=config_file),
        cache=True,
        reload=FileWatchTrigger(debounce=0.1),
        on_reload=on_reload,
        on_error=on_error,
    )
    @dataclass
    class AppConfig:
        workers: int

    assert AppConfig().workers == 2

    config_file.write_text('{"workers": 4}')
    assert reloaded.wait(5.0), "on_reload did not fire in time"
    assert AppConfig().workers == 4

    config_file.write_text('{"workers": "many"}')
    assert failed.wait(5.0), "on_error did not fire in time"
    # A failed reload keeps the last good config.
    assert AppConfig().workers == 4

    ok = registry.get_sample_value("config_reloads_total", {"status": "ok"})
    errors = registry.get_sample_value(
        "config_reloads_total", {"status": "error"}
    )
    assert ok == 1
    assert errors == 1

    last = registry.get_sample_value("config_last_reload_timestamp_seconds")
    assert last is not None
