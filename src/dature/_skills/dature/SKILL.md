---
name: dature
description: Write or change application configuration with the dature library (type-safe config loader for Python dataclasses). Use when code imports `dature`, or when the task is to load settings from YAML/JSON/JSON5/TOML/INI/.env/environment variables/Docker secrets/CLI/Vault/Consul/AWS/Azure/GCP into a dataclass, merge several config sources, validate config, mask secrets, name-map keys, or reload config at runtime.
license: Apache-2.0
metadata:
  library: dature
---

# Working with dature

The schema is a plain stdlib `@dataclass`, each place the data comes from is a `Source` object, and `dature.load(...)` ties them together. Docs: https://dature.readthedocs.io/en/stable/ (index for LLMs: [llms.txt](https://dature.readthedocs.io/en/stable/llms.txt), everything in one file: [llms-full.txt](https://dature.readthedocs.io/en/stable/llms-full.txt)). Source of the installed version: `python -c "import dature, pathlib; print(pathlib.Path(dature.__file__).parent)"`.

## Rules

1. Nested sections are nested dataclasses. A field without a default is required.
2. One `Source` class per format; never parse files by hand. Several sources merge, the **last** one wins.
3. Function mode `dature.load(source, ..., schema=Config)` returns a new instance every call. Decorator mode `@dature.load(source)` above `@dataclass` makes `Config()` return a cached instance; explicit constructor arguments win. `reload=`, `cache=`, `stale_on_error=` work only there (or with `dature.Loader`).
4. Every source is validated on the fields it provides, then the merged object is built. All errors are reported together.
5. Values in errors are masked: `<REDACTED>` is correct behaviour. `masking_mode="none"` shows them while debugging; never commit it.
6. Point at a schema field with `F[Config].field`, not a string (`F["Config"].field` in decorator mode).
7. Do not invent parameters: check `help(dature.load)`, the installed source or [api-reference](https://dature.readthedocs.io/en/stable/api-reference/index.md).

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

mypy reports `call-arg` on decorated classes: add `plugins = ["dature.mypy_plugin"]`.

## Sources at a glance

`JsonSource`, `Json5Source`, `Yaml11Source`, `Yaml12Source`, `Toml10Source`, `Toml11Source`, `IniSource` (needs `prefix="section"`), `EnvFileSource`, `EnvSource`, `DockerSecretsSource(dir_=...)`, `ArgparseSource(parser=...)`; remote: `VaultSource`, `ConsulSource`, `EtcdSource`, `ZookeeperSource`, `AwsSsmSource`, `AwsSecretsManagerSource`, `AzureAppConfigSource`, `AzureKeyVaultSource`, `GcpSecretManagerSource`.

Extras: `dature[yaml]`, `[json5]`, `[toml]`, `[vault]`, `[consul]`, `[etcd]`, `[zookeeper]`, `[aws]`, `[azure-appconfig]`, `[azure-keyvault]`, `[gcp]`, `[watch]` (file-watch reload), `[secure]` (heuristic secret detection). JSON, INI, `.env`, env vars and Docker secrets need none. Prefer `Yaml12Source`: 1.1 turns `yes`/`no`/`on`/`off` into booleans. Parameters shared by all sources: [api-reference](https://dature.readthedocs.io/en/stable/api-reference/index.md).

## Topics

Read the page before touching the topic; the pitfalls are what the page will not make obvious.

- **Merging** — [basic](https://dature.readthedocs.io/en/stable/basic/merging/index.md), [strategies](https://dature.readthedocs.io/en/stable/advanced/merge-strategies/index.md), [field groups](https://dature.readthedocs.io/en/stable/advanced/field-groups/index.md), [skipping](https://dature.readthedocs.io/en/stable/advanced/skip-behaviors/index.md). Nested sections merge key by key, lists and scalars are replaced whole (`field_merges={F[Config].tags: "append"}`). Skip flags do not rescue an empty load.
- **Naming** — [naming](https://dature.readthedocs.io/en/stable/basic/naming/index.md), [field paths](https://dature.readthedocs.io/en/stable/basic/field-paths/index.md), [nested resolve](https://dature.readthedocs.io/en/stable/advanced/nested-resolve/index.md). Env `prefix` includes the underscore (`APP_`) and nesting is `__` (`APP_DB__HOST`); for files `prefix` is a dotted path into the document. `field_mapping` beats `name_style`.
- **Validation** — [validation](https://dature.readthedocs.io/en/stable/basic/validation/index.md), [strict mode](https://dature.readthedocs.io/en/stable/advanced/strict-mode/index.md). Constraints go in `Annotated[int, (V >= 1) & (V <= 65535)]`; chained `3 <= V.len() <= 10` does not work. Unknown keys are ignored unless `strict="error"`. Catch `dature.errors.DatureConfigError`, not bare `Exception`.
- **Secrets** — [masking](https://dature.readthedocs.io/en/stable/basic/masking/index.md), [special types](https://dature.readthedocs.io/en/stable/advanced/special-types/index.md). Type secrets `SecretStr` (`from dature.fields import SecretStr`), keep them out of committed files, list their source last so it overrides defaults.
- **Custom sources and types** — [sources](https://dature.readthedocs.io/en/stable/advanced/custom_sources/index.md), [types](https://dature.readthedocs.io/en/stable/advanced/custom_types/index.md), [remote](https://dature.readthedocs.io/en/stable/advanced/remote/custom/index.md). Subclass `dature.sources.base.Source` or `FileSource`, call `super().__post_init__()` first, import the third-party parser inside the method.
- **Caching and reload** — [caching](https://dature.readthedocs.io/en/stable/advanced/caching/index.md), [reloading](https://dature.readthedocs.io/en/stable/advanced/reloading/index.md). Decorator mode caches forever by default; a failed reload keeps the last good config.
- **Configuration of dature itself** — [configure](https://dature.readthedocs.io/en/stable/basic/configure/index.md). `DATURE_*` variables are read once at first use; `dature.Dature(...)` is the explicit equivalent.
- **Environment expansion** — [env-expansion](https://dature.readthedocs.io/en/stable/advanced/env-expansion/index.md). `${VAR:-default}` is expanded in values and `file=` paths; `$$` is a literal `$`.
- **Command line** — [dature CLI](https://dature.readthedocs.io/en/stable/basic/cli/index.md) (`validate`, `inspect`, `generate-defaults`, `skills`; `validate` is a good CI gate), [argparse source](https://dature.readthedocs.io/en/stable/advanced/cli/argparse/index.md).
- **Remote stores** — `advanced/remote/<vault|consul|etcd|zookeeper|ssm|secrets_manager|azure_app_config|azure_key_vault|gcp_secret_manager>/index.md` under the docs base URL.
- **Cross-source references, conditional sources** — [refs](https://dature.readthedocs.io/en/stable/advanced/cross_source_refs/index.md), [when](https://dature.readthedocs.io/en/stable/advanced/conditional_sources/index.md). No `[development]`/`[production]` sections: build the source list in Python or use `when=`.
- **Framework recipes** (FastAPI, Litestar, Django, Celery, dishka, FastStream, Huey, Alembic, pytest, OpenTelemetry, Prometheus) — [recipes](https://dature.readthedocs.io/en/stable/recipes/index.md).

Related skills: `dature-debug` when a load fails or a value is not what you expect; `dature-migrate` when moving from pydantic-settings, Dynaconf, Hydra, python-decouple or raw `os.environ`.
