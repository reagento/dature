import threading
from dataclasses import dataclass

import boto3
from huey import MemoryHuey
from moto import mock_aws

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(Name="myapp/mail", SecretString='{"greeting": "hello"}')

reloaded = threading.Event()


@dature.load(
    dature.AwsSecretsManagerSource(name="myapp/mail", region_name="us-east-1"),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=lambda _: reloaded.set(),  # only needed to wait in this check
)
@dataclass(frozen=True)
class MailConfig:
    greeting: str


huey = MemoryHuey(immediate=True)


@huey.task()
def greet(name: str) -> str:
    # read per task: the current cached version, no consumer restart
    return f"{MailConfig().greeting}, {name}"


assert greet.call_local("Ann") == "hello, Ann"

secrets.put_secret_value(
    SecretId="myapp/mail", SecretString='{"greeting": "bonjour"}'
)
assert reloaded.wait(5.0), "the reload trigger did not fire in time"

assert greet.call_local("Ann") == "bonjour, Ann"
mock.stop()
