from dature import JsonSource
from dature import load as dl
from tests.cli.generate_defaults_fixtures._models import Settings


def build():
    return dl(JsonSource(file="c.json", prefix="app"), schema=Settings)
