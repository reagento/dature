import asyncio
import os
from dataclasses import dataclass
from pathlib import Path

from faststream import FastStream
from faststream.rabbit import RabbitBroker, RabbitQueue, TestRabbitBroker

import dature

os.environ["BROKER_QUEUE"] = "greetings"  # a real variable beats the file


@dataclass
class BrokerConfig:
    url: str
    queue: str


config = dature.load(
    dature.EnvFileSource(
        file=Path(__file__).parent / "sources" / "static.env", prefix="BROKER_"
    ),
    dature.EnvSource(prefix="BROKER_"),
    schema=BrokerConfig,
)

broker = RabbitBroker(config.url)
app = FastStream(broker)
received: list[str] = []


@broker.subscriber(RabbitQueue(config.queue))
async def handle(message: str) -> None:
    received.append(message)


async def main() -> None:
    async with TestRabbitBroker(broker) as test_broker:
        await test_broker.publish("hello", queue=config.queue)


asyncio.run(main())
assert received == ["hello"]
