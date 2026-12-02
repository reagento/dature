"""Models shared by the ``generate-defaults`` fixture modules."""

from dataclasses import dataclass, field


@dataclass
class Db:
    host: str = "localhost"
    port: int = 5432


@dataclass
class Settings:
    app_name: str = "demo"
    debug: bool = False
    db: Db = field(default_factory=Db)
