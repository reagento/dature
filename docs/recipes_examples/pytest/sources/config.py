from dataclasses import dataclass

import dature
from dature import FixedIntervalTrigger


@dataclass
class DbConfig:
    host: str
    port: int = 5432


def dsn(config: DbConfig) -> str:
    return f"postgresql://{config.host}:{config.port}/app"


def load_db_config() -> DbConfig:
    return dature.load(
        dature.AwsSecretsManagerSource(
            name="myapp/db", region_name="us-east-1"
        ),
        dature.EnvSource(prefix="APP_DB_"),
        schema=DbConfig,
    )


@dature.load(
    dature.AwsSecretsManagerSource(
        name="myapp/settings", region_name="us-east-1"
    ),
    dature.EnvSource(prefix="APP_"),
)
@dataclass
class Settings:
    greeting: str
    debug: bool = False


@dature.load(
    dature.AwsSecretsManagerSource(name="myapp/flags", region_name="us-east-1"),
    cache=True,
    reload=FixedIntervalTrigger(interval=0.1),
)
@dataclass(frozen=True)
class Flags:
    beta: bool = False
