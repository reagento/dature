---
description: >-
  Use dature in Alembic's env.py: take the database URL from the same schema as the application instead of committing credentials to alembic.ini.
---

# Alembic

`alembic.ini` is committed, so credentials do not belong there. Alembic runs `env.py` before
every command — that is where dature supplies the URL, from the same schema the app uses.

## Install

```bash
pip install dature alembic
```

## Schema and URL

The settings dataclass builds its own SQLAlchemy URL, so `alembic.ini` never sees the password:

```python
--8<-- "docs/recipes_examples/alembic/alembic_env_config.py"
```

`EnvSource(prefix="DB_")` maps `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` and `DB_NAME`;
swap it for YAML, `.env` or Vault without touching `env.py`. The password is a
[`SecretStr`](../advanced/special-types.md#secretstr): `get_secret_value()` is called only when
building the URL, and it stays masked in errors and debug output. Prefer split fields over a
single `url: str`, which is an ordinary value in logs.

## In env.py

The example builds a standalone `alembic.config.Config`; in `env.py` the same object is
`context.config`. This block is illustrative — it needs a real Alembic project, so CI does not
run it:

```python title="env.py"
import dature
from alembic import context
from db_settings import DbSettings

db = dature.load(dature.EnvSource(prefix="DB_"), schema=DbSettings)
context.config.set_main_option("sqlalchemy.url", db.sqlalchemy_url)
```

`set_main_option()` must run before `context.configure()`; after that both online
(`upgrade head`) and offline (`upgrade head --sql`) use the URL. `alembic.ini` keeps only
non-secret settings — `prepend_sys_path = .` makes a sibling `db_settings.py` importable.

## Related

- [Masking](../basic/masking.md)
- [Special Types](../advanced/special-types.md) — `SecretStr`
