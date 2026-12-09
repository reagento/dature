import os
from dataclasses import asdict, dataclass

from celery import Celery

import dature

os.environ["WORKER_GREETING"] = "hello"


@dataclass
class CelerySettings:
    broker_url: str = "memory://"
    result_backend: str = "cache+memory://"
    task_always_eager: bool = True
    task_store_eager_result: bool = True
    task_default_max_retries: int = 1


@dataclass
class WorkerConfig:
    greeting: str
    celery: CelerySettings


config = dature.load(dature.EnvSource(prefix="WORKER_"), schema=WorkerConfig)

celery_app = Celery("recipe")
celery_app.conf.update(asdict(config.celery))


@celery_app.task(name="greet")
def greet(name: str) -> str:
    return f"{config.greeting}, {name}"


assert greet.delay("Ann").get() == "hello, Ann"  # pyright: ignore[reportFunctionMemberAccess]
