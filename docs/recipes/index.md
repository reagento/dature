---
description: >-
  Recipes for wiring dature into dishka, FastAPI, Litestar, Django Modern REST, Celery, FastStream, Huey, Alembic, pytest, pre-commit, OpenTelemetry and Prometheus.
---

# Recipes

dature is framework-agnostic: it has no plugins, no base classes to inherit, and no global
state to initialise. An "integration" is therefore a small pattern — where to call
`dature.load()`, how to keep the loaded config reachable, and what to do when it changes.

Every Python example is a complete file imported from `docs/recipes_examples/` and run in CI.
The `assert` lines are the expected result: if the page says it works, CI has checked it.
In the dynamic examples, `threading.Event` and `reloaded.wait(...)` are part of that test
scaffolding — they let the file wait for the background reload before asserting. An application
does not need them: the next read already returns the reloaded config.

| Recipe | What it covers |
|--------|----------------|
| [Dishka](dishka.md) | Provide config from a DI container; request-scoped config with hot reload |
| [FastAPI](fastapi.md) | Static config with fail-fast, dynamic config with hot reload, test overrides |
| [Litestar](litestar.md) | Static config with `Provide`, dynamic config with hot reload, test overrides |
| [Django Modern REST](django_modern_rest.md) | Build `settings.py` from a dature schema, dmr controllers |
| [Celery](celery.md) | Load config per worker process; eager tasks in tests |
| [FastStream](faststream.md) | Static broker URL and queues; dynamic per-message switches; `TestRabbitBroker` |
| [Huey](huey.md) | Static task configuration; dynamic per-task settings; in-memory consumer for tests |
| [Alembic](alembic.md) | Database URL from dature instead of `alembic.ini` |
| [pytest](pytest.md) | Fake remote secrets with moto; function mode, static decorator, reload |
| [Pre-commit & CI](pre-commit.md) | Validate configs before they reach production |
| [OpenTelemetry](opentelemetry.md) | A span for every load and reload, `OK` or `ERROR`, without leaking secrets |
| [Prometheus](prometheus.md) | Reload counters and a last-success gauge from `on_reload`/`on_error` |

## Two modes, one rule

- **Function mode** — `dature.load(source, schema=Config)` returns a new instance on every
  call. Use it in request handlers, per-test fixtures and anywhere a fresh read is cheap.
- **Decorator mode** — `@dature.load(source, cache=True, ...)` on the dataclass makes
  `Config()` return the same cached instance. Use it when loading is expensive (files, remote
  stores) and when you want [background reloading](../advanced/reloading.md).

`reload=` is only available in decorator mode: in function mode the loader is discarded after
the single call, so there is nothing for a trigger to update. See
[reload= and function mode](../advanced/reloading.md#reload-and-function-mode).

## Static or dynamic

Framework recipes with two variants share the same trade-off:

| | Static | Dynamic |
|---|---|---|
| Config changes | on restart | on a running process |
| Use when | most services | feature flags, limits, per-message switches |
| Cost | none | one background thread per process |

## Hot reload needs an outside change

A process cannot change its own environment, so a dynamic example reads a source that changes
from outside: an AWS Secrets Manager secret (Vault, Consul or a mounted ConfigMap work the
same way). The examples fake AWS in-process with [moto](https://github.com/getmoto/moto), so
they run with no network or credentials. To use real AWS, drop the `moto` lines and install
`dature[aws]`.

## Common reload caveats

These hold for every dynamic recipe; a page lists only what is specific to its framework.

- **Callbacks run on one shared thread** (`dature-reload`), not in the event loop. Keep
  `on_reload`/`on_error` fast and never touch asyncio objects from them.
- **Every worker process reloads independently**, so for a short window workers can serve
  different versions — see [Background Reloading](../advanced/reloading.md#execution-model).
- **A failed reload never replaces the config.** `on_error` is called and readers keep the last
  good version ([`stale_on_error`](../advanced/caching.md#stale_on_error-keeping-the-last-good-config)).
- **Values captured at startup do not follow a reload** — middleware, CORS, connection pools.
  Restart to change those.
- `FileWatchTrigger` reacts to file changes instead of polling (needs `dature[watch]`).
