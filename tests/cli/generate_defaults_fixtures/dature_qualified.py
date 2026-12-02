import dature
from tests.cli.generate_defaults_fixtures._models import Settings


def build():
    return dature.load(dature.JsonSource(file="c.json", prefix="app"), schema=Settings)
