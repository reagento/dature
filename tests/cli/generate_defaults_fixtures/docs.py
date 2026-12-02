from dataclasses import dataclass, field

from dature import EnvFileSource, load


@dataclass
class Settings:
    api_key: str = field(doc="Key for the upstream API")
    port: int = field(default=8080, doc="HTTP port")


def build():
    return load(EnvFileSource(file=".env"), schema=Settings)
