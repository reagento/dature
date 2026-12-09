import os
from dataclasses import dataclass

from dishka import Provider, Scope, make_container, provide

import dature

os.environ["APP_DB_HOST"] = "db.internal"
os.environ["APP_DB_PORT"] = "5432"


@dataclass
class DbConfig:
    host: str
    port: int


class ConfigProvider(Provider):
    scope = Scope.APP

    @provide
    def config(self) -> DbConfig:
        return dature.load(dature.EnvSource(prefix="APP_DB_"), schema=DbConfig)


container = make_container(ConfigProvider())
config = container.get(DbConfig)

assert config.host == "db.internal"
assert config.port == 5432

container.close()
