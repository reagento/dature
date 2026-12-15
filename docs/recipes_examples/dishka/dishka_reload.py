import threading
from dataclasses import dataclass

import boto3
from dishka import Provider, Scope, make_container, provide
from moto import mock_aws

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(Name="myapp/config", SecretString='{"greeting": "hello"}')

reloaded = threading.Event()


def on_reload(_config: "HotConfig") -> None:
    reloaded.set()  # only needed to wait in this check


@dature.load(
    dature.AwsSecretsManagerSource(
        name="myapp/config", region_name="us-east-1"
    ),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=on_reload,
)
@dataclass
class HotConfig:
    greeting: str


class ConfigProvider(Provider):
    # REQUEST scope + a cached decorator class: every injection gets the
    # current cached instance, and the background trigger swaps it in place.
    scope = Scope.REQUEST

    @provide
    def config(self) -> HotConfig:
        return HotConfig()


container = make_container(ConfigProvider())

# In a web app the dishka integration opens this child container per request.
with container() as request_container:
    config = request_container.get(HotConfig)

assert config.greeting == "hello"

secrets.put_secret_value(
    SecretId="myapp/config", SecretString='{"greeting": "bonjour"}'
)
# 5.0 is a give-up ceiling, not a sleep: wait() returns as soon as the reload
# thread calls on_reload, which is one interval away at the earliest.
assert reloaded.wait(5.0), "the reload trigger did not fire in time"

with container() as request_container:
    assert request_container.get(HotConfig).greeting == "bonjour"

container.close()
mock.stop()
