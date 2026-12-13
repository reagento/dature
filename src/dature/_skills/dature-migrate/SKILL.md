---
name: dature-migrate
description: Migrate a Python project's configuration to the dature library from pydantic-settings (BaseSettings), Dynaconf, Hydra/OmegaConf, python-decouple, configparser or hand-written os.environ / os.getenv parsing. Use when the user asks to replace or move off one of these, to consolidate scattered settings into one typed config, or to compare dature with them.
license: Apache-2.0
metadata:
  library: dature
---

# Migrating configuration to dature

Result to aim for: one stdlib `@dataclass` per config shape, a short explicit list of sources, and no behaviour change for deployments (same env var names, same files) unless the user asks for one.

Load the `dature` skill for the API details; this skill is the migration playbook.

## Procedure

1. **Inventory the current config.** List every setting: name, type, default, where it comes from (env var, file, secret store, CLI), who reads it. Note env var prefixes, the file formats and the current **priority order**.
2. **Write the dataclasses.** Group settings into nested dataclasses by section. Copy defaults. Required settings have no default. Replace validation with `Annotated[..., V...]` or root validators (see the `dature` skill, validation reference).
3. **Translate the sources, keeping the priority.** dature's default is `last_wins`: list sources from lowest to highest priority. A typical old order "defaults < file < env" becomes `load(file_source, EnvSource(prefix=...), schema=...)`.
4. **Keep the public shape.** If the rest of the code does `from app.settings import settings`, keep that name: build the instance once (`settings = dature.load(..., schema=Settings)`) or use decorator mode and `Settings()`.
5. **Replace usages.** Attribute access stays attribute access. Dictionary-style access (`settings["X"]`, `settings.get("X")`) becomes attribute access on the dataclass. `model_dump()` becomes `dataclasses.asdict(config)`.
6. **Prove equivalence.** Run the application's tests, then compare real values: `dature inspect --schema pkg.settings:Settings --source ... --masking-mode none --format text` and check each field's origin. Remember that errors mask values by default.
7. **Generate artefacts and a gate.** `dature generate-defaults --schema pkg.settings:Settings --output .env.example` keeps the example env file in sync; add `dature validate ...` to CI or pre-commit.
8. **Remove the old dependency** only after the tests pass and no import of it remains.

Do not rename env variables or config keys during the migration unless asked; use `prefix`, `nested_sep`, `name_style` and `field_mapping` to match the existing names.

## From pydantic-settings

| pydantic-settings | dature |
|-------------------|--------|
| `class Settings(BaseSettings)` | plain `@dataclass` |
| `model_config = SettingsConfigDict(env_prefix="APP_")` | `EnvSource(prefix="APP_")` |
| `env_nested_delimiter="__"` | `nested_sep="__"` (already the default) |
| `env_file=".env"` | `EnvFileSource(file=".env")` |
| `secrets_dir="/run/secrets"` | `DockerSecretsSource(dir_="/run/secrets")` |
| `toml_file` / `yaml_file` / `json_file` + `settings_customise_sources` | `Toml11Source(file=...)`, `Yaml12Source(file=...)`, `JsonSource(file=...)` listed in `load()` |
| `Field(alias="X")`, `validation_alias` | `field_mapping={F[Settings].field: "X"}` (a tuple gives several aliases); or `name_style` |
| `alias_generator=to_camel` | `name_style="lower_camel"` |
| `SecretStr` | `from dature.fields import SecretStr` |
| `Field(ge=1, le=65535)` | `Annotated[int, (V >= 1) & (V <= 65535)]` |
| `@field_validator` | `V.check(func, error_message=...)` inside `Annotated`, or a custom validator |
| `@model_validator(mode="after")` | `root_validators=(V.root(func, error_message=...),)` |
| fixed priority init > env > dotenv > secrets > file > defaults | source order in `load()` (later wins); explicit constructor arguments win in decorator mode |
| `Settings()` | `dature.load(..., schema=Settings)` or decorator mode + `Settings()` |
| `model_dump()` | `dataclasses.asdict(config)` |
| `extra="forbid"` | `strict="error"` |
| CLI (`CliSettingsSource`) | `ArgparseSource(parser=...)` |

Differences to mention to the user: dature configs are dataclasses, so there is no automatic re-validation on assignment; secrets are masked in all errors by default; broken or missing files can be skipped explicitly (`skip_if_broken`, `skip_if_missing`).

## From Dynaconf

| Dynaconf | dature |
|----------|--------|
| `Dynaconf(settings_files=["a.toml", "b.yaml"])` | one source per file, in priority order |
| `settings.FOO` (dynamic) | typed dataclass field `config.foo` — define the schema first |
| `envvar_prefix="MYAPP"` | `EnvSource(prefix="MYAPP_")` |
| `environments=True` / `[development]` sections | no built-in sections: pick the file by environment in code, or split into `config.<env>.yaml` with `skip_if_missing=True` |
| `Validator("PORT", gte=1)` | `Annotated[int, V >= 1]` |
| `dynaconf_merge` for lists | `field_merges={F[Config].tags: "append"}` |
| `@format` / `@jinja` templates | `${VAR:-default}` expansion; no templating engine |
| `settings.get("X", default)` | field default |
| `.secrets.toml` | a separate source, ignored by git, listed after the main file |

dature has no feature-flag system and no framework extensions for Flask/Django; see the recipes.

## From Hydra / OmegaConf

| Hydra | dature |
|-------|--------|
| structured config dataclass | the same dataclass, without `@hydra.main` |
| defaults list / config groups | several sources merged with a strategy; file choice in plain Python |
| `${oc.env:VAR}` | `${VAR}` / `${VAR:-default}` |
| command-line overrides `db.port=3306` | `ArgparseSource` (subparsers map to nested fields) |
| `instantiate()`, multirun sweeps, output directories | not provided; keep Hydra for ML sweeps, use dature for application config |

Hydra changes the working directory and logging; removing it removes that behaviour, so check code relying on relative paths.

## From python-decouple, configparser, os.environ

| Before | After |
|--------|-------|
| `config("PORT", default=8000, cast=int)` | `port: int = 8000` |
| `config("DEBUG", cast=bool)` | `debug: bool` (strings like `true`/`false` are coerced) |
| `os.environ["DB_URL"]` / `os.getenv("X")` scattered through the code | one dataclass loaded once at startup, so a missing variable fails fast with the field name |
| `int(os.getenv("PORT", "8000"))` | `port: int = 8000` |
| lists parsed with `.split(",")` | JSON in the variable (`'["a","b"]'`) is parsed into `list[str]`; for comma lists keep a `type_loaders` converter |
| `configparser.ConfigParser()` | `IniSource(file=..., prefix="section")` |
| `.env` via `python-dotenv` | `EnvFileSource(file=".env")` (reads the file, does not mutate `os.environ`) |

Searching the code for `os.environ`, `os.getenv`, `config(`, `settings.` finds the call sites to replace.

## Checklist before finishing

- [ ] Every previous setting exists in the schema with the same default.
- [ ] Env var names and file paths are unchanged (or the change is documented).
- [ ] Source order reproduces the old priority; verified with `dature inspect`.
- [ ] Secrets are typed `SecretStr` or covered by `secret_field_names`; no `masking_mode="none"` left in code.
- [ ] `.env.example` regenerated; `dature validate` runs in CI.
- [ ] Old dependency and its imports are gone; tests pass.

More: https://dature.readthedocs.io/en/latest/comparison/why-not-pydantic-settings/ , https://dature.readthedocs.io/en/latest/comparison/why-not-dynaconf/ , https://dature.readthedocs.io/en/latest/comparison/why-not-hydra/
