import asyncio
import threading
from dataclasses import dataclass

import boto3
from faststream.rabbit import RabbitBroker, TestRabbitBroker
from moto import mock_aws

import dature
from dature import FixedIntervalTrigger

# moto fakes AWS in-process: no network, no credentials.
mock = mock_aws()
mock.start()
secrets = boto3.client("secretsmanager", region_name="us-east-1")
secrets.create_secret(Name="myapp/switches", SecretString='{"paused": false}')

reloaded = threading.Event()


@dature.load(
    dature.AwsSecretsManagerSource(
        name="myapp/switches", region_name="us-east-1"
    ),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
    on_reload=lambda _: reloaded.set(),  # only needed to wait in this check
)
@dataclass(frozen=True)
class Switches:
    paused: bool = False


broker = RabbitBroker("amqp://localhost:5672/")
processed: list[str] = []


@broker.subscriber("orders")
async def handle(message: str) -> None:
    if Switches().paused:  # read per message: the current cached version
        return
    processed.append(message)


async def main() -> None:
    async with TestRabbitBroker(broker) as test_broker:
        await test_broker.publish("first", queue="orders")

        secrets.put_secret_value(
            SecretId="myapp/switches", SecretString='{"paused": true}'
        )
        await asyncio.to_thread(reloaded.wait, 5.0)
        await test_broker.publish("second", queue="orders")


asyncio.run(main())
assert processed == ["first"]
mock.stop()
