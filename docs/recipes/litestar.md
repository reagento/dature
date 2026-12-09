---
description: >-
  Use dature with Litestar: a static config provided by name to handlers, or a dynamic config that hot-reloads from a secret store.
---

# Litestar

Litestar resolves a named dependency in a handler signature. A dature settings class is just
another factory for `Provide`: `cache=True` keeps the loaded data inside dature, so no
`app.state` or module-level instance is needed. Pick a [static or dynamic](index.md#static-or-dynamic)
variant.

## Install

```bash
pip install dature litestar
pip install "dature[aws]"  # only for the dynamic example
```

## Static config

=== "litestar_static.py"

    ```python
    --8<-- "docs/recipes_examples/litestar/litestar_static.py"
    ```

=== "static.env"

    ```text
    --8<-- "docs/recipes_examples/litestar/sources/static.env"
    ```

The `.env` file is the base and `APP_*` variables override it (later sources win). The
dependency is keyed by the parameter name, so every handler that declares `settings` gets it;
`sync_to_thread=False` says the factory is cheap. `cache=True` loads on the first `Settings()`,
so a broken config raises `DatureConfigError` (with the field path) on the first request. To
fail at startup instead, call `get_settings()` once in `on_startup`.

In tests, provide another object under the same name (`test_app` in the example).

## Dynamic config

```python
--8<-- "docs/recipes_examples/litestar/litestar_dynamic.py"
```

`reload=` re-reads the secret in the background and `Provide(get_flags)` calls `Flags()` per
request, so a handler sees one consistent version; `frozen=True` stops it from mutating the
shared data. The source is a faked AWS secret — see
[why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- Values captured at startup (middleware, CORS, pools) do not follow a reload.
- See [common reload caveats](index.md#common-reload-caveats) for threads, workers and failed
  reloads.

## Related

- [FastAPI](fastapi.md) — the same two variants with `Depends`
- [Prometheus](prometheus.md) — metrics from `on_reload`/`on_error`
