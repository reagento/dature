from dature import JsonSource, load
from tests.cli.generate_defaults_fixtures._models import Settings


def build():
    return load(JsonSource(file="c.json", prefix="app"), schema=Settings)
