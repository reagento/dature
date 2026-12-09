from dataclasses import dataclass


@dataclass
class Db:
    host: str
    port: int


@dataclass
class Settings:
    db: Db
