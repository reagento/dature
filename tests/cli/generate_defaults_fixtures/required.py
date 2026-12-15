from dataclasses import dataclass

from dature import JsonSource, load


@dataclass
class Settings:
    host: str
    port: int = 80


def build():
    return load(JsonSource(file="c.json"), schema=Settings)
