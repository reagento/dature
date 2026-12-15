import threading
from dataclasses import dataclass

import boto3
from litestar import Litestar, get
from litestar.di import Provide
from litestar.testing import TestClient
from moto import mock_aws

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(
    Name="myapp/flags", SecretString='{"feature_beta": false}'
)

reloaded = threading.Event()


@dature.load(
    dature.AwsSecretsManagerSource(name="myapp/flags", region_name="us-east-1"),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=lambda _: reloaded.set(),  # only needed to wait in this check
)
@dataclass(frozen=True)
class Flags:
    feature_beta: bool = False


def get_flags() -> Flags:
    return Flags()


@get("/beta")
async def beta(flags: Flags) -> dict[str, bool]:
    return {"enabled": flags.feature_beta}


app = Litestar(
    route_handlers=[beta],
    dependencies={"flags": Provide(get_flags, sync_to_thread=False)},
)

with TestClient(app) as client:
    assert client.get("/beta").json() == {"enabled": False}

    secrets.put_secret_value(
        SecretId="myapp/flags", SecretString='{"feature_beta": true}'
    )
    assert reloaded.wait(5.0), "the reload trigger did not fire in time"
    assert client.get("/beta").json() == {"enabled": True}

mock.stop()
