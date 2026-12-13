# Naming, prefixes, field paths: rules and pitfalls

Full reference: https://dature.readthedocs.io/en/latest/basic/naming/ and https://dature.readthedocs.io/en/latest/basic/field-paths/.

- **Priority:** `field_mapping` beats `name_style`, which beats identical names. `field_mapping` takes `{F[Config].field: "key"}`; a tuple of keys gives several aliases and the first one present in the source wins.
- **`F` is the way to name a schema field** (`F[Config].db.host`, string form `F["Config"].field` in decorator mode). It is checked immediately: a typo raises `AttributeError` at definition time. It is not the same as `dature.ref` / `"${@tag.key}"`, which copies a *value* from another source.
- **`prefix` means different things.** Env sources: keep keys that start with the prefix and strip it (`APP_` — include the underscore). File sources: dotted path into a nested object (`"app.database"`). INI files need a section: `IniSource(file=..., prefix="app")`.
- **Aliases are relative to the prefix.** `"HOST"` with `prefix="APP_"` matches `APP_HOST`. `dature.Absolute("HOST")` matches the raw key whatever the prefix.
- **Nested env variables use `nested_sep`** (default `"__"`): `APP_DB__HOST` with `prefix="APP_"` fills `config.db.host`. Do not use single underscores for nesting.
- **JSON inside an env value is parsed** (`APP_TAGS='["a","b"]'`). If both a JSON value and flat keys exist for a section, `nested_resolve_strategy` (`"flat"` by default, or `"json"`) decides, and `nested_resolve={F[C].db: "json"}` overrides it per field.
- `name_style` values: `lower_snake`, `upper_snake`, `lower_camel`, `upper_camel`, `lower_kebab`, `upper_kebab`.

```python
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import dature


@dataclass
class DbConfig:
    database_url: str
    pool_size: int


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "db.json"
    path.write_text(json.dumps({"db_url": "postgresql://localhost/app", "pool": 10}))

    config = dature.load(
        dature.JsonSource(
            file=path,
            field_mapping={
                dature.F[DbConfig].database_url: "db_url",
                dature.F[DbConfig].pool_size: ("pool", "pool_size"),
            },
        ),
        schema=DbConfig,
    )

assert config.database_url == "postgresql://localhost/app"
assert config.pool_size == 10
```
