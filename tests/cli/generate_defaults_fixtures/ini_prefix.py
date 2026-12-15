from dature import IniSource, load
from tests.cli.generate_defaults_fixtures._models import Settings


def build():
    return load(IniSource(file="c.ini", prefix="app"), schema=Settings)
