from dataclasses import dataclass, field

from dature import EnvFileSource, load


@dataclass
class Db:
    host: str = "localhost"


@dataclass
class Settings:
    api_key: str = "k"
    db: Db = field(default_factory=Db)


def build():
    return load(EnvFileSource(file=".env", prefix="APP_"), schema=Settings)
