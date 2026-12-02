from dataclasses import dataclass

from dature import JsonSource, load


@dataclass
class Stale:
    stale_name: str = "stale"


def build():
    return load(JsonSource(file="stale.json"), schema=Stale)
