from dature import JsonSource, Loader
from tests.cli.generate_defaults_fixtures._models import Settings

config = Loader(JsonSource(file="c.json", prefix="app"), schema=Settings)
