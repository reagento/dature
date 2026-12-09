import os
from dataclasses import dataclass

from alembic.config import Config

import dature
from dature.fields.secret_str import SecretStr

os.environ.update(
    DB_HOST="db.internal",
    DB_PORT="5433",
    DB_USER="app",
    DB_PASSWORD="s3cret",
    DB_NAME="billing",
)


@dataclass
class DbSettings:
    host: str = "localhost"
    port: int = 5432
    user: str = "postgres"
    password: SecretStr = SecretStr("")
    name: str = "postgres"

    @property
    def sqlalchemy_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )


db = dature.load(dature.EnvSource(prefix="DB_"), schema=DbSettings)

# In env.py the same Alembic config is available as context.config.
alembic_config = Config()
alembic_config.set_main_option("sqlalchemy.url", db.sqlalchemy_url)

assert alembic_config.get_main_option("sqlalchemy.url") == db.sqlalchemy_url
assert db.sqlalchemy_url.endswith("@db.internal:5433/billing")
# SecretStr masks itself everywhere except get_secret_value().
assert str(db.password) == "**********"
