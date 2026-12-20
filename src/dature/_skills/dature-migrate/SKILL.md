---
name: dature-migrate
description: Migrate a Python project's configuration to the dature library from pydantic-settings (BaseSettings), Dynaconf, Hydra/OmegaConf, python-decouple, configparser or hand-written os.environ / os.getenv parsing. Use when the user asks to replace or move off one of these, to consolidate scattered settings into one typed config, or to compare dature with them.
license: Apache-2.0
metadata:
  library: dature
---

# Migrating configuration to dature

Aim for one stdlib `@dataclass` per config shape, a short explicit list of sources, and no behaviour change for deployments (same env var names, same files) unless the user asks. Use the `dature` skill for the API.

## Procedure

1. **Inventory** every setting: name, type, default, origin (env, file, secret store, CLI), readers, and the current **priority order**.
2. **Dataclasses**: nested by section, defaults copied, required settings without a default, validation as `Annotated[..., V...]` or root validators ([validation](https://dature.readthedocs.io/en/stable/basic/validation/index.md)).
3. **Sources in priority order**, lowest first (`last_wins`): old "defaults < file < env" becomes `load(file_source, EnvSource(prefix=...), schema=...)`.
4. **Keep the public shape**: `from app.settings import settings` keeps working, via `settings = dature.load(..., schema=Settings)` or decorator mode.
5. **Replace usages**: `settings["X"]` / `.get("X")` become attributes; `model_dump()` becomes `dataclasses.asdict(config)`.
6. **Prove equivalence**: run the tests, then `dature inspect --schema pkg.settings:Settings --source ... --masking-mode none --format text` and compare each field's origin ([CLI](https://dature.readthedocs.io/en/stable/basic/cli/index.md)).
7. **Gate**: `dature generate-defaults --schema ... --output .env.example` keeps the example in sync; add `dature validate ...` to CI or [pre-commit](https://dature.readthedocs.io/en/stable/recipes/pre-commit/index.md).
8. **Remove the old dependency** only when tests pass and no import of it remains.

Do not rename env variables or config keys unless asked; match existing names with `prefix`, `nested_sep`, `name_style`, `field_mapping` ([naming](https://dature.readthedocs.io/en/stable/basic/naming/index.md)).

## Mapping tables

- **pydantic-settings** — [table and differences](https://dature.readthedocs.io/en/stable/comparison/why-not-pydantic-settings/index.md#migrating-from-pydantic-settings). Fixed priority init > env > dotenv > secrets > file becomes source order.
- **Dynaconf** — [table](https://dature.readthedocs.io/en/stable/comparison/why-not-dynaconf/index.md#migrating-from-dynaconf). No `[development]` sections: choose the file in code or use `skip_if_missing=True`.
- **Hydra / OmegaConf** — [table](https://dature.readthedocs.io/en/stable/comparison/why-not-hydra/index.md#migrating-from-hydra-omegaconf). Hydra changes the working directory and logging; check code that relies on relative paths.

| python-decouple, configparser, os.environ | dature |
|-------------------------------------------|--------|
| `config("PORT", default=8000, cast=int)`, `int(os.getenv("PORT", "8000"))` | `port: int = 8000` |
| `config("DEBUG", cast=bool)` | `debug: bool` (`true`/`false` strings are coerced) |
| `os.environ["DB_URL"]` scattered in code | one dataclass loaded at startup; a missing variable fails fast with the field name |
| lists via `.split(",")` | JSON in the variable (`'["a","b"]'`); for comma lists keep a `type_loaders` converter |
| `configparser.ConfigParser()` | `IniSource(file=..., prefix="section")` |
| `.env` via `python-dotenv` | `EnvFileSource(file=".env")` (does not mutate `os.environ`) |

Find call sites with `os.environ`, `os.getenv`, `config(`, `settings.`.

## Before finishing

- [ ] Every old setting exists with the same default; env names and file paths are unchanged (or the change is documented).
- [ ] Source order reproduces the old priority, checked with `dature inspect`.
- [ ] Secrets are `SecretStr` or covered by `secret_field_names`; no `masking_mode="none"` left ([masking](https://dature.readthedocs.io/en/stable/basic/masking/index.md)).
- [ ] `.env.example` regenerated, `dature validate` in CI, old dependency and imports gone, tests pass.
