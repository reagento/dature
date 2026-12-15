from dataclasses import dataclass

from dature import EnvFileSource, IniSource, JsonSource, load


@dataclass
class DB:
    host: str
    port: int = 5432


@dataclass
class Settings:
    # required — no value to write
    api_key: str
    workers: int
    ratio: float
    debug: bool
    tags: list[str]
    db: DB

    # optional — the default is written
    name: str = "demo"
    retries: int = 3
    verbose: bool = False
    sentry_dsn: str | None = None


def build() -> Settings:
    return load(
        JsonSource(file="config.json"),
        IniSource(file="config.ini", prefix="app"),
        EnvFileSource(file=".env", prefix="APP_"),
        schema=Settings,
    )
