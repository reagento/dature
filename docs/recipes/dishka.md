---
description: >-
  Use dature with dishka: one provider builds the config once at APP scope, or a REQUEST-scoped provider serves a hot-reloaded config.
---

# Dishka

[Dishka](https://dishka.readthedocs.io/) builds objects from factories and owns their
lifetime. A provider method calls `dature.load()` and returns the config; the scope decides
how long it lives.

## Install

```bash
pip install dature dishka
pip install "dature[aws]"  # only for the reload example
```

## APP scope: load once

For a config that never reloads, use a `Scope.APP` provider. It loads on first injection:

```python
--8<-- "docs/recipes_examples/dishka/dishka_provider.py"
```

Loading inside the provider rather than at import keeps the failure point explicit: a broken
config raises `DatureConfigError` when `DbConfig` is first resolved, not on import.

## REQUEST scope: hot-reloaded config

For config that changes without a restart, combine a
[cached decorator class](../advanced/caching.md) with a `REQUEST`-scoped provider:

```python
--8<-- "docs/recipes_examples/dishka/dishka_reload.py"
```

Every injection calls `HotConfig()`, which returns the current cached instance; the background
trigger replaces it in place. The source is a faked AWS secret — see
[why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- `REQUEST`-scoped objects resolve from a child container, not the one `make_container()`
  returns — hence `with container() as request_container`.
- See [common reload caveats](index.md#common-reload-caveats).

## Related

- [Background Reloading](../advanced/reloading.md) — triggers, callbacks, execution model
- [Caching](../advanced/caching.md) — `cache=`, TTL, `stale_on_error`
