from dataclasses import dataclass

from dature import JsonSource, load


@dataclass
class ServiceB:
    b_name: str = "b"


def build():
    return load(JsonSource(file="b.json"), schema=ServiceB)
