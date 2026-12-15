---
description: >-
  Use dature with FastAPI: a static config that fails fast at startup, or a dynamic config that hot-reloads from a secret store.
---

# FastAPI

One settings class, no `app.state` and no module-level instance: dature's own cache holds the
loaded data and `get_settings()` is a plain `Depends` target. Pick a
[static or dynamic](index.md#static-or-dynamic) variant.

## Install

```bash
pip install dature fastapi
pip install "dature[aws]"  # only for the dynamic example
```

## Static config

=== "fastapi_static.py"

    ```python
    --8<-- "docs/recipes_examples/fastapi/fastapi_static.py"
    ```

=== "static.env"

    ```text
    --8<-- "docs/recipes_examples/fastapi/sources/static.env"
    ```

The `.env` file is the base and `APP_*` variables override it (later sources win). `cache=True`
loads lazily, on the first `Settings()`, so a broken config raises `DatureConfigError` (with the
field path) on the first request. To fail at startup instead, call `get_settings()` once in a
FastAPI `lifespan`.

In tests, `app.dependency_overrides[get_settings]` replaces the dependency — no files or
variables involved (the last lines of the example).

## Dynamic config

```python
--8<-- "docs/recipes_examples/fastapi/fastapi_dynamic.py"
```

`reload=` re-reads the secret in the background. `Depends` calls `Flags()` once per request, so
a handler sees one consistent version, and `frozen=True` stops it from mutating the shared
data. The source is a faked AWS secret — see [why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- Anything FastAPI reads while building the app (CORS origins, the database pool) is fixed at
  startup — use the static variant for it.
- See [common reload caveats](index.md#common-reload-caveats) for threads, workers and failed
  reloads.

## Related

- [Prometheus](prometheus.md) — metrics from `on_reload`/`on_error`
- [Pre-commit & CI](pre-commit.md) — validate the config before deploy
- [Masking](../basic/masking.md) — keep secrets out of logs and error reports
