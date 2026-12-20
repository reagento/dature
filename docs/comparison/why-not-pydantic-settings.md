---
description: >-
  dature vs pydantic-settings: stdlib dataclasses instead of Pydantic models, 8 config formats, explicit multi-source merge strategies, and field-group overrides.
---

# Why Not pydantic-settings?

pydantic-settings is a mature, well-maintained library backed by the Pydantic ecosystem. It has built-in CLI support, JSON/YAML/TOML file sources, and strong validation via Pydantic's Rust core.

The trade-off is coupling: your config must be a Pydantic model, custom types need Pydantic-specific schemas, and advanced merging or format handling requires writing custom `SettingsSource` classes. dature takes a different approach — stdlib dataclasses, 8 formats out of the box, and explicit merge control.

## Side-by-Side

| | pydantic-settings | dature |
|---|---|---|
| **Base class** | `BaseSettings` (Pydantic model) | stdlib `@dataclass` |
| **Formats** | `.env`, env vars, JSON, YAML, TOML + custom sources | YAML (1.1/1.2), JSON, JSON5, TOML (1.0/1.1), INI, `.env`, env vars, Docker secrets |
| **Merging** | Fixed priority order (init > env > dotenv > secrets > defaults) | 4 strategies + per-field rules (`"append"`, `"prepend"`, field groups, etc.) |
| **Skip broken sources** | No | Yes — `skip_if_broken`, `skip_field_if_invalid` |
| **Field groups** | No | Yes — enforce related fields are overridden together |
| **Naming conventions** | `alias` / `alias_generator` (`to_camel`, `to_pascal`, `to_snake`) | Built-in `name_style` (6 conventions) + explicit `field_mapping` with multiple aliases |
| **CLI** | Built-in `CliSettingsSource` with subcommands, async support | [`ArgparseSource`](../advanced/cli/argparse.md) (any depth of subparsers mapped to nested fields) + [custom CLI sources](../advanced/cli/custom.md) for click/typer; plus `dature inspect` / `dature validate` ([CLI](../basic/cli.md)) for config inspection |
| **Secrets** | `SecretStr`, `secrets_dir`, nested secrets directories | `SecretStr`, auto-masking in errors/logs (by type, name pattern, or heuristic) |
| **ENV expansion** | No | `${VAR:-default}` syntax in all file formats + file paths (`Toml11Source(file="$DIR/config.toml")`) |
| **Error messages** | Pydantic `ValidationError` | Human-readable: source file, line number, context snippet |
| **Debug / audit** | No | `debug=True` — which source provided each value |
| **Validation** | Pydantic `field_validator`, `model_validator` (pre/post), constraints | `Annotated` validators, root validators, custom validators, `__post_init__` |
| **Ecosystem** | FastAPI, SQLModel, LangChain integration | [Framework-agnostic](../recipes/index.md) |
| **Dependency** | pydantic (Rust core) | adaptix + stdlib dataclasses |

## dataclasses, Not Pydantic Models

pydantic-settings requires your config to inherit from `BaseSettings`, which is a Pydantic model. This means:

- **Every instantiation runs full Pydantic validation** — even inside your own code where the data is already valid. This is 3-4x slower than a plain dataclass.
- **Your config is coupled to Pydantic's type system** — custom types need Pydantic-specific validators, serializers, and `__get_pydantic_core_schema__`.
- **Inheritance gets complex** — mixing `BaseSettings` with other classes can cause metaclass conflicts.

dature uses **stdlib `@dataclass`** — no vendor lock-in, no magic metaclasses, no performance overhead on instantiation. Your config classes are plain Python that works with any library.

```python
--8<-- "docs/examples/comparison/why-not-pydantic-settings/pydantic_settings_basic.py:example"
```

## Multi-Source Merging That Actually Works

pydantic-settings merges sources by simple priority: env vars override `.env` file, which overrides defaults. That's it.

dature gives you **real merge control**:

```python
--8<-- "docs/examples/comparison/why-not-pydantic-settings/pydantic_settings_merge.py:example"
```

- Broken or missing `local.yaml`? Silently skipped.
- Need lists to be appended instead of replaced? Set `merge_strategy` per field.
- Need to enforce that `db_host` and `db_port` are always overridden together? Use field groups.

With pydantic-settings, implementing any of these requires writing custom `SettingsSource` classes.

## Format Support

pydantic-settings v2 added built-in `JsonConfigSettingsSource`, `YamlConfigSettingsSource`, and `TomlConfigSettingsSource`. But each must be explicitly configured and wired into `settings_customise_sources`:

```python
# pydantic-settings
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        toml_file="config.toml",
    )

    @classmethod
    def settings_customise_sources(cls, settings_cls, **kwargs):
        return (
            kwargs["init_settings"],
            kwargs["env_settings"],
            TomlConfigSettingsSource(settings_cls),
        )
```

dature uses explicit Source subclasses — no boilerplate:

```python
--8<-- "docs/examples/comparison/why-not-pydantic-settings/pydantic_settings_formats.py:example"
```

dature also supports INI, JSON5, and YAML 1.1/1.2 + TOML 1.0/1.1 version variants — formats that pydantic-settings doesn't cover.

Need a custom format? Subclass `Source` — one method to implement, not an entire `SettingsSource`.

## Error Messages You Can Actually Read

pydantic-settings gives you a Pydantic `ValidationError` — a wall of JSON-like text with type names and location tuples:

```
validation error for Settings
port
  Input should be a valid integer, unable to parse string as an integer
    [type=int_parsing, input_value='abc', input_type=str]
```

dature tells you **where** the problem is and underlines the exact value:

```
Config loading errors (1)

  [port]  Bad string format
   ├── port: "abc"
   │         ^^^
   └── FILE 'config.yaml', line 2
```

Source file, line number, the actual config line, and caret underline pointing at the problematic value. No guessing.

## What pydantic-settings Does Better

To be fair — pydantic-settings has mature features that dature doesn't:

- **CLI generation** — pydantic-settings can generate the whole CLI from your settings model (`CliSettingsSource`, including subcommands and async entrypoints). dature does not generate a parser or async CLI entrypoints: it consumes already-parsed input from an [`argparse.ArgumentParser`](../advanced/cli/argparse.md) or custom sources for click/typer.
- **Pydantic ecosystem** — seamless integration with FastAPI, SQLModel, LangChain. If you're already in this ecosystem, pydantic-settings is the natural fit.
- **Validation power** — Pydantic's `field_validator` and `model_validator` with `mode="before"` / `mode="after"`, computed fields, and the full Pydantic constraint system are more feature-rich than dature's validators.
- **`pyproject.toml` source** — built-in `PyprojectTomlConfigSettingsSource` reads settings directly from `pyproject.toml`.
- **Nested secrets directories** — `NestedSecretsSettingsSource` maps directory structure to nested model fields.
- **Active ecosystem** — large community, frequent releases, extensive third-party documentation.

## When to Use pydantic-settings

pydantic-settings is a reasonable choice if:

- Pydantic is already your core dependency
- You need CLI argument parsing for your settings
- You're building on FastAPI/SQLModel and want tight integration
- You rely on Pydantic's advanced validator features (computed fields, `mode="before"`)
- The fixed priority merge order (init > env > dotenv > secrets) is sufficient

For **multi-source merging, format variety, human-readable errors, and stdlib dataclasses** — dature.

## Migrating from pydantic-settings

| pydantic-settings | dature |
|-------------------|--------|
| `class Settings(BaseSettings)` | plain `@dataclass` |
| `model_config = SettingsConfigDict(env_prefix="APP_")` | `EnvSource(prefix="APP_")` |
| `env_nested_delimiter="__"` | `nested_sep="__"` (already the default) |
| `env_file=".env"` | `EnvFileSource(file=".env")` |
| `secrets_dir="/run/secrets"` | `DockerSecretsSource(dir_="/run/secrets")` |
| `toml_file` / `yaml_file` / `json_file` + `settings_customise_sources` | `Toml11Source(file=...)`, `Yaml12Source(file=...)`, `JsonSource(file=...)` listed in `load()` |
| `Field(alias="X")`, `validation_alias` | `field_mapping={F[Settings].field: "X"}` (a tuple gives several aliases) |
| `alias_generator=to_camel` | `name_style="lower_camel"` |
| `SecretStr` | `from dature.fields import SecretStr` |
| `Field(ge=1, le=65535)` | `Annotated[int, (V >= 1) & (V <= 65535)]` |
| `@field_validator` | `V.check(func, error_message=...)` inside `Annotated`, or a custom validator |
| `@model_validator(mode="after")` | `root_validators=(V.root(func, error_message=...),)` |
| Fixed priority init > env > dotenv > secrets > file > defaults | source order in `load()` (later wins); explicit constructor arguments win in decorator mode |
| `Settings()` | `dature.load(..., schema=Settings)` or decorator mode + `Settings()` |
| `model_dump()` | `dataclasses.asdict(config)` |
| `extra="forbid"` | `strict="error"` |
| `CliSettingsSource` | `ArgparseSource(parser=...)` |

Differences to keep in mind: dature configs are dataclasses, so there is no automatic re-validation on assignment; secrets are masked in all errors by default; broken or missing files can be skipped explicitly (`skip_if_broken`, `skip_if_missing`).
