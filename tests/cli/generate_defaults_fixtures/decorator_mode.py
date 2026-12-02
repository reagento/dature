from dataclasses import dataclass, field

from dature import JsonSource, load
from tests.cli.generate_defaults_fixtures._models import Db


@load(JsonSource(file="c.json", prefix="app"))
@dataclass
class Settings:
    app_name: str = "demo"
    debug: bool = False
    db: Db = field(default_factory=Db)
