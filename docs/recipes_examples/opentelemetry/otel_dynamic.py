import threading
from dataclasses import dataclass

import boto3
from moto import mock_aws
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import StatusCode

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(
    Name="myapp/db", SecretString='{"host": "db-1", "port": 5432}'
)

exporter = InMemorySpanExporter()
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
tracer = provider.get_tracer("app")

reloaded = threading.Event()
failed = threading.Event()


def on_reload(_config: "DbConfig") -> None:
    with tracer.start_as_current_span("config.reload") as span:
        span.set_status(StatusCode.OK)
    reloaded.set()  # only needed to wait in this check


def on_error(error: Exception) -> None:
    with tracer.start_as_current_span("config.reload") as span:
        span.record_exception(error)
        span.set_status(StatusCode.ERROR)
    failed.set()  # only needed to wait in this check


@dature.load(
    dature.AwsSecretsManagerSource(name="myapp/db", region_name="us-east-1"),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=on_reload,
    on_error=on_error,
)
@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int


assert DbConfig().host == "db-1"

secrets.put_secret_value(
    SecretId="myapp/db", SecretString='{"host": "db-2", "port": 5432}'
)
assert reloaded.wait(5.0), "the reload trigger did not fire in time"
assert DbConfig().host == "db-2"

secrets.put_secret_value(
    SecretId="myapp/db", SecretString='{"host": "db-3", "port": "not-a-number"}'
)
assert failed.wait(5.0), "the failed reload was not reported"

# One good reload, then an error span per tick while the secret stays broken.
reload_span, *error_spans = exporter.get_finished_spans()
assert reload_span.status.status_code == StatusCode.OK
assert error_spans  # as much as reloads happens in the interval
assert all(s.status.status_code == StatusCode.ERROR for s in error_spans)
# dature redacts values in its errors, so the span never carries the input.
assert "not-a-number" not in str(error_spans[0].events[0].attributes)

# A failed reload keeps the last good config.
assert DbConfig().host == "db-2"
mock.stop()
