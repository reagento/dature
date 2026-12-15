---
description: >-
  Use dature with FastStream: a static config for the broker URL and queues, or a dynamic config that flips handler behaviour on a running consumer.
---

# FastStream

A FastStream app is a broker plus subscribers. dature supplies the broker URL and queue names
at startup (static), or switches that handlers read per message and that change without a
restart (dynamic). Both examples run with `TestRabbitBroker`, so no RabbitMQ is needed.

## Install

```bash
pip install dature 'faststream[rabbit]'
pip install "dature[aws]"  # only for the dynamic example
```

## Static config

=== "faststream_static.py"

    ```python
    --8<-- "docs/recipes_examples/faststream/faststream_static.py"
    ```

=== "static.env"

    ```text
    --8<-- "docs/recipes_examples/faststream/sources/static.env"
    ```

The broker and the `@broker.subscriber(...)` decorator need the values at import, so this is
function mode: the `.env` file is the base, `BROKER_*` variables override it, and a broken
config raises `DatureConfigError` before the app starts.

## Dynamic config

```python
--8<-- "docs/recipes_examples/faststream/faststream_dynamic.py"
```

The handler reads `Switches()` on every message, so a flip applies to the next message. The
source is a faked AWS secret — see [why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- **Only per-message values follow a reload.** The broker URL and queue names are fixed when
  the app is built; `reload=` does not rebuild the connection.
- See [common reload caveats](index.md#common-reload-caveats) for threads, workers and failed
  reloads.

## Related

- [FastAPI](fastapi.md) — the same two variants for a web app
- [Caching](../advanced/caching.md) — `cache=` and `stale_on_error`
