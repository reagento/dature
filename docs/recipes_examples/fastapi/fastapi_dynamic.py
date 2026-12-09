import threading
from dataclasses import dataclass

import boto3
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from moto import mock_aws

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process, so the example runs without credentials or network.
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


app = FastAPI()


@app.get("/beta")
def beta(flags: Flags = Depends(get_flags)) -> dict[str, bool]:
    return {"enabled": flags.feature_beta}


with TestClient(app) as client:
    assert client.get("/beta").json() == {"enabled": False}

    # An operator rotates the secret:
    secrets.put_secret_value(
        SecretId="myapp/flags", SecretString='{"feature_beta": true}'
    )
    assert reloaded.wait(5.0), "the reload trigger did not fire in time"
    assert client.get("/beta").json() == {"enabled": True}

mock.stop()
