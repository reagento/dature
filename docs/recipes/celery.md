---
description: >-
  Use dature with Celery: all app and worker settings from one schema, loaded once per forked worker process.
---

# Celery

Celery workers are separate processes, and prefork workers are forked from a parent. Settings
that the app and its tasks read can be loaded at import; anything that must live per worker —
a reload thread, a connection built from secrets — is loaded after the fork.

## Install

```bash
pip install dature celery
```

## Task module

All `celery_app.conf` settings live in a nested dataclass and reach Celery in one call:

```python
--8<-- "docs/recipes_examples/celery/celery_recipe.py"
```

`conf.update(asdict(config.celery))` is the whole integration. Nested paths use a double
underscore in ENV: `WORKER_CELERY__TASK_DEFAULT_MAX_RETRIES=3`. `task_always_eager=True` runs
tasks inline — keep it for tests, not production.

## Worker processes

Anything loaded before the fork is inherited, and a reload thread started in the parent does
not follow into children. Load in `worker_process_init` instead:

```python
--8<-- "docs/recipes_examples/celery/celery_worker_init.py"
```

`cache=True` keeps the loaded data for the process — `WorkerConfig()` never re-reads the
sources, and each forked child starts with an empty cache. The broker URL is assembled from
`scheme`/`host`/`port`/`user`/`password`/`vhost`, with the password kept as a `SecretStr`.
The same rule applies to `reload=`: register it in the child.

## Caveats

- **Task arguments are serialised.** Do not pass config objects; pass IDs and look settings up
  in the worker.
- **Beat is a separate process.** Load config in its entrypoint too.
- Remote sources reload per worker — see
  [common reload caveats](index.md#common-reload-caveats).

## Related

- [Background Reloading](../advanced/reloading.md)
- [Huey](huey.md) and [FastStream](faststream.md) — the same load-per-process idea
