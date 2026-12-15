from dataclasses import dataclass

from dature import JsonSource, load


@dataclass
class ServiceA:
    a_name: str = "a"


def build():
    return load(JsonSource(file="a.json"), schema=ServiceA)
