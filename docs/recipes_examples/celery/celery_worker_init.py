import os
from dataclasses import dataclass

from celery import Celery
from celery.signals import worker_process_init

import dature
from dature.fields.secret_str import SecretStr

os.environ.update(
    WORKER_HOST="rabbit.internal",
    WORKER_PORT="5672",
    WORKER_USER="app",
    WORKER_PASSWORD="s3cret",
)

celery_app = Celery("recipe")


@dature.load(dature.EnvSource(prefix="WORKER_"), cache=True)
@dataclass
class WorkerConfig:
    scheme: str = "amqp"
    host: str = "localhost"
    port: int = 5672
    user: str = "guest"
    password: SecretStr = SecretStr("guest")
    vhost: str = "/"

    @property
    def broker_url(self) -> str:
        return (
            f"{self.scheme}://{self.user}:"
            f"{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.vhost}"
        )


@worker_process_init.connect
def init_worker(**_: object) -> None:
    # dature caches per process: each forked child loads the config once.
    celery_app.conf.broker_url = WorkerConfig().broker_url


config = WorkerConfig()
init_worker()
assert celery_app.conf.broker_url == config.broker_url
assert config.broker_url.endswith("@rabbit.internal:5672//")
# SecretStr masks itself everywhere except get_secret_value().
assert str(config.password) == "**********"
