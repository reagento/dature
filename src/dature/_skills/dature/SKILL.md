---
name: dature
description: Write or change application configuration with the dature library (type-safe config loader for Python dataclasses). Use when code imports `dature`, or when the task is to load settings from YAML/JSON/JSON5/TOML/INI/.env/environment variables/Docker secrets/CLI/Vault/Consul/AWS/Azure/GCP into a dataclass, merge several config sources, validate config, mask secrets, name-map keys, or reload config at runtime.
license: Apache-2.0
metadata:
  library: dature
---

# Working with dature

dature loads configuration into a plain stdlib `@dataclass`. There is no base class: the schema is a dataclass, each place the data comes from is a `Source` object, and `dature.load(...)` ties them together.

Everything below describes the installed version. When something here is not enough, read the docs at https://dature.readthedocs.io/ (machine-readable: https://dature.readthedocs.io/llms-full.txt) or the installed source:

```bash
python -c "import dature, pathlib; print(pathlib.Path(dature.__file__).parent)"
```

## Core rules

1. **The schema is a dataclass.** Nested sections are nested dataclasses. Fields without a default are required; a nested dataclass whose fields all have defaults is not required.
2. **One `Source` class per format.** Pick it by format; do not parse files by hand. YAML/JSON5/TOML and remote stores need an extra (`pip install "dature[yaml]"`); see "Sources at a glance" below.
3. **Two modes.**
   - Function mode — `dature.load(source, ..., schema=Config)` returns a new instance on every call.
   - Decorator mode — `@dature.load(source, ...)` above `@dataclass`; `Config()` then returns a cached instance, and explicit constructor arguments win over loaded values. `reload=`, `cache=` and `stale_on_error=` only work here (or with `dature.Loader`).
4. **Several sources merge.** `dature.load(a, b, schema=Config)`: the default `strategy="last_wins"` lets later sources override earlier ones, nested sections merge key by key, lists and scalars are replaced. See [merging](references/merging.md).
5. **Every source is validated on the fields it provides**, then the merged object is built. All errors are collected and reported together with field path, value and source location.
6. **Values in errors are masked by default** (`masking_mode="all"` prints `<REDACTED>` for every value). That is correct behaviour, not a bug. To see real values while debugging pass `masking_mode="none"` — never commit that.
7. **Use `F[Config].field` (not strings) to point at a schema field** in `field_mapping`, `field_merges`, `field_groups`, validators and similar parameters. In decorator mode, where the class does not exist yet, use `F["Config"].field`.
8. **Do not invent parameters.** If unsure whether `load()` or a `Source` accepts something, check `help(dature.load)`, the installed source or `api-reference/` in the docs.

## Minimal examples

Function mode, environment variables with a prefix:

```python
import os
from dataclasses import dataclass

import dature

os.environ["APP_HOST"] = "0.0.0.0"
os.environ["APP_PORT"] = "8080"


@dataclass
class AppConfig:
    host: str
    port: int
    debug: bool = False


config = dature.load(dature.EnvSource(prefix="APP_"), schema=AppConfig)

assert config.host == "0.0.0.0"
assert config.port == 8080
assert config.debug is False
```

Decorator mode (cached instance):

```python
import os
from dataclasses import dataclass

import dature

os.environ["SVC_NAME"] = "billing"


@dature.load(dature.EnvSource(prefix="SVC_"))
@dataclass
class Settings:
    name: str
    workers: int = 4


settings = Settings()
assert settings.name == "billing"
assert Settings(workers=8).workers == 8  # explicit arguments win
```

Decorated classes confuse mypy (`call-arg`); enable the bundled plugin: `[tool.mypy] plugins = ["dature.mypy_plugin"]`.

## Sources at a glance

`JsonSource`, `Json5Source`, `Yaml11Source`, `Yaml12Source`, `Toml10Source`, `Toml11Source`, `IniSource` (needs `prefix="section"`), `EnvFileSource`, `EnvSource`, `DockerSecretsSource(dir_=...)`, `ArgparseSource(parser=...)`, and remote ones: `VaultSource`, `ConsulSource`, `EtcdSource`, `ZookeeperSource`, `AwsSsmSource`, `AwsSecretsManagerSource`, `AzureAppConfigSource`, `AzureKeyVaultSource`, `GcpSecretManagerSource`.

Extras: YAML `dature[yaml]`, JSON5 `dature[json5]`, TOML `dature[toml]`, remote stores `dature[vault]`, `[consul]`, `[etcd]`, `[zookeeper]`, `[aws]`, `[azure-appconfig]`, `[azure-keyvault]`, `[gcp]`, file-watch reload `dature[watch]`, heuristic secret detection `dature[secure]`. JSON, INI, `.env`, env vars and Docker secrets need nothing. Prefer `Yaml12Source` over `Yaml11Source` (1.1 turns `yes`/`no`/`on`/`off` into booleans).

Every source takes `prefix`, `name_style`, `field_mapping`, `validators`, `expand_env_vars`, `skip_field_if_invalid`, `type_loaders`, `tag`, `when`, `strict`; file sources add `file`, `config_dirs`, `encoding`, `skip_if_broken`, `skip_if_missing`; env-style sources add `nested_sep`.

## Easy-to-miss behaviour

- Decorator mode **caches forever by default**; `cache=False` or `cache=timedelta(...)` change that. Function mode never caches — use `dature.Loader` for a cached function-mode config.
- `reload=FixedIntervalTrigger(interval=...)` / `FileWatchTrigger(...)` (decorator mode or `Loader` only) swaps in a fresh instance in the background; a failed reload keeps the last good config; values copied at startup (pools, middleware) do not follow.
- `DATURE_*` environment variables set defaults (`DATURE_LOADING__CACHE`, `DATURE_LOADING__STRICT`, `DATURE_MASKING__MASKING_MODE`, ...) and are read once at first use. `dature.Dature(loading=..., masking=..., vault=...)` is the explicit, immutable equivalent.
- `$VAR` / `${VAR:-default}` inside values and `file=` paths are expanded by default; `$$` is a literal `$`.
- File sources look at the given path first, then in per-OS config directories (`config_dirs` controls it; `()` disables).
- The `dature` console script has `validate`, `inspect`, `generate-defaults` (writes `.env.example`/yaml/toml/json/md from schema defaults, updates existing files in place) and `skills`. `dature validate --schema pkg.mod:Settings --source 'type=dature.Yaml12Source,file=config.yaml'` is a good CI/pre-commit gate (exit 0 / 1 / 2).

## Which reference to read

| Task | Read |
|------|------|
| Several sources, strategies, per-field merge, field groups, skipping broken sources | [references/merging.md](references/merging.md) |
| Config key differs from the field name, env prefixes, nested env vars | [references/naming-and-paths.md](references/naming-and-paths.md) |
| Constraints, root validators, strict mode, error handling | [references/validation.md](references/validation.md) |
| Secrets, `SecretStr`, masking, special types | [references/secrets-and-masking.md](references/secrets-and-masking.md) |
| Custom source, custom type loader, custom validator | [references/extending.md](references/extending.md) |

## Where the full documentation is

Base URL `https://dature.readthedocs.io/en/latest/` (everything in one file for LLMs: `llms-full.txt`).

| Topic | Page |
|-------|------|
| Formats, all `Source` parameters | `introduction/`, `api-reference/` |
| Remote stores | `advanced/remote/<vault\|consul\|etcd\|zookeeper\|ssm\|secrets_manager\|azure_app_config\|azure_key_vault\|gcp_secret_manager>/` |
| Caching, `Loader`, `stale_on_error` | `advanced/caching/` |
| Background reload | `advanced/reloading/` |
| `Dature` instance, `DATURE_*` variables | `basic/configure/` |
| Command line | `basic/cli/` |
| CLI sources (argparse, click) | `advanced/cli/argparse/`, `advanced/cli/custom/` |
| Cross-source references, conditional sources | `advanced/cross_source_refs/`, `advanced/conditional_sources/` |
| Framework recipes (FastAPI, Litestar, Django, Celery, dishka, FastStream, Huey, Alembic, pytest, OpenTelemetry, Prometheus) | `recipes/` |

Related skills: `dature-debug` when a load fails or a value is not what you expect; `dature-migrate` when moving a project from pydantic-settings, Dynaconf, Hydra, python-decouple or raw `os.environ`.
