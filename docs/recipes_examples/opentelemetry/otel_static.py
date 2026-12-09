import contextlib
import os
from dataclasses import dataclass
from pathlib import Path

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import StatusCode

import dature
from dature.errors import DatureConfigError
from dature.fields.secret_str import SecretStr

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
tracer = provider.get_tracer("app")


@dataclass
class DbConfig:
    host: str
    port: int
    password: SecretStr


def load_config() -> DbConfig:
    # An exception inside the span is recorded on it and sets the status.
    with tracer.start_as_current_span("config.load"):
        return dature.load(
            dature.EnvFileSource(
                file=Path(__file__).parent / "sources" / "static.env",
                prefix="APP_DB_",
            ),
            dature.EnvSource(prefix="APP_DB_"),  # env overrides the file
            schema=DbConfig,
        )


load_config()

os.environ["APP_DB_PORT"] = "not-a-number"
with contextlib.suppress(DatureConfigError):
    load_config()

ok, failed = exporter.get_finished_spans()
assert ok.status.status_code != StatusCode.ERROR
assert failed.status.status_code == StatusCode.ERROR
# dature redacts values in its errors, so the span never carries the input.
assert "not-a-number" not in str(failed.events[0].attributes)
