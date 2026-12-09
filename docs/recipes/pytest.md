---
description: >-
  Test a dature config without touching Vault, Consul or AWS: fake the service with moto and cover function mode, the static decorator and reloads.
---

# pytest

In production the config is assembled from an external store and the environment; locally
there may be no access to that store. Replace the **service**, not the config: `moto` fakes AWS
in-process, so the unchanged loader code reads fake secrets with no network or credentials.

## Install

```bash
pip install "dature[aws]" pytest moto
```

## Test setup

Production code stays exactly as it ships:

```python title="config.py"
--8<-- "docs/recipes_examples/pytest/sources/config.py"
```

The test package does the faking:

```python title="conftest.py"
--8<-- "docs/recipes_examples/pytest/sources/conftest.py"
```

- **The mock starts once and is never stopped.** `Flags` reloads in the background and its
  thread keeps polling until the process exits — stopping the mock earlier would send those
  polls to the real AWS. Each test gets known values from the autouse fixture.
- **`DATURE_LOADING__CACHE=false`** is set before the app is imported. `cache=` reads its
  default from the environment once, at the first `@dature.load`; without this line every
  decorated class would cache its first load for the whole session. It is a dature switch, not
  a branch in the code under test — see [Caching](../advanced/caching.md).
- **No `when=`, no `if testing`.** Tests exercise the same source list production does.

## Function mode

```python title="test_function_mode.py"
--8<-- "docs/recipes_examples/pytest/sources/test_function_mode.py"
```

`dature.load()` re-reads every source on each call, so `monkeypatch.setenv` is enough to change
a value. `DatureConfigError` is an exception group: `exc_info.value.exceptions` holds one
`FieldLoadError` per failed field, and its `field_path` names the field. Code that merely
*takes* a config is tested on a hand-built instance, with no loading at all.

## Decorator, static

```python title="test_decorator_static.py"
--8<-- "docs/recipes_examples/pytest/sources/test_decorator_static.py"
```

Because the cache is off, two tests can put different values into the secret and each sees its
own. `Settings(greeting="mocked")` still calls the loader for the remaining fields — explicit
arguments are an overlay, not a replacement — which is why the mock has to be in place.

## Decorator, dynamic

```python title="test_decorator_dynamic.py"
--8<-- "docs/recipes_examples/pytest/sources/test_decorator_dynamic.py"
```

`cache=True` stays on `Flags`, so the test proves the reload itself: after `put_secret_value`
the next trigger tick picks up the new secret, and the test waits for it instead of sleeping a
fixed interval.

## Other stores

The same split works for any remote source: fake the SDK client (as moto fakes boto3) and
leave `VaultSource`, `ConsulSource` and friends in place.

## Related

- [Caching](../advanced/caching.md) — `cache=`, `DATURE_LOADING__CACHE`, `cache_engine`
- [Configure](../basic/configure.md) — every `DATURE_*` variable
- [FastAPI](fastapi.md) — `dependency_overrides`, the framework-level counterpart
