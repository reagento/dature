---
description: >-
  Use dature with Huey: a static config loaded once per consumer, or a dynamic config that tasks read per call.
---

# Huey

A Huey consumer is a separate process that imports your task module. dature supplies the
`Huey` parameters at startup (static), or settings that tasks read per call and that change
without a restart (dynamic). Both examples use `MemoryHuey(immediate=True)`, which runs tasks
synchronously, so no Redis is needed.

## Install

```bash
pip install dature huey
pip install "dature[aws]"  # only for the dynamic example
```

## Static config

=== "huey_static.py"

    ```python
    --8<-- "docs/recipes_examples/huey/huey_static.py"
    ```

=== "static.env"

    ```text
    --8<-- "docs/recipes_examples/huey/sources/static.env"
    ```

The `Huey` instance and the `@huey.task()` decorators are built at import, so this is function
mode: the `.env` file is the base, `HUEY_*` variables override it, and a broken config raises
`DatureConfigError` before the consumer pulls its first task. In production, swap the
in-memory instance for `RedisHuey(config.app_name, url=config.redis_url)` and drop
`immediate=True`.

## Dynamic config

```python
--8<-- "docs/recipes_examples/huey/huey_dynamic.py"
```

The task reads `MailConfig()` on every call, so the next task already sees the new value. The
source is a faked AWS secret — see [why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- **`immediate=True` is for tests.** It bypasses the queue; do not ship it.
- **Only per-task values follow a reload.** The connection and queue name are fixed when the
  `Huey` instance is built.
- **Pass IDs, not config objects,** as task arguments: arguments are serialised.
- See [common reload caveats](index.md#common-reload-caveats) for threads, workers and failed
  reloads.

## Related

- [Celery](celery.md) — the heavier sibling recipe
- [FastStream](faststream.md) — the same two variants for a message broker
