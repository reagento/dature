import os
from dataclasses import dataclass
from pathlib import Path

from huey import MemoryHuey

import dature

os.environ["HUEY_GREETING"] = "hi"  # a real variable beats the file


@dataclass
class WorkerConfig:
    app_name: str
    greeting: str


config = dature.load(
    dature.EnvFileSource(
        file=Path(__file__).parent / "sources" / "static.env", prefix="HUEY_"
    ),
    dature.EnvSource(prefix="HUEY_"),
    schema=WorkerConfig,
)

huey = MemoryHuey(config.app_name, immediate=True)


@huey.task()
def greet(name: str) -> str:
    return f"{config.greeting}, {name}"


assert huey.name == "mailer"
assert greet.call_local("Ann") == "hi, Ann"
