---
description: >-
  Use dature with Django Modern REST: one config schema mapped onto Django settings, with a reload that updates the values Django reads per request.
---

# Django Modern REST

Django settings are uppercase constants read once per process, so keep dature out of them: one
module builds the config, `settings.py` maps it onto Django's constants.

## Install

```bash
pip install "dature[aws]" django django-modern-rest
```

## Three files

=== "config.py"

    ```python
    --8<-- "docs/recipes_examples/django_modern_rest/sources/config.py"
    ```

=== "settings.py"

    ```python
    --8<-- "docs/recipes_examples/django_modern_rest/sources/settings.py"
    ```

=== "run.py"

    ```python
    --8<-- "docs/recipes_examples/django_modern_rest/run.py"
    ```

`DJANGO_` maps `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` onto the fields, nested
dataclasses use a double underscore (`DJANGO_DATABASE__HOST`) and lists are JSON. A second
source, an AWS Secrets Manager secret, carries the flags that change at runtime (`debug`).
Django's own `DJANGO_SETTINGS_MODULE` shares the prefix but matches no field, so dature ignores
it. The secret key is a [`SecretStr`](../advanced/special-types.md#secretstr):
`get_secret_value()` is the only place the raw value appears. The load runs at import, so a
broken environment fails `manage.py` startup with `DatureConfigError`.

## Reload

`AppConfig.dmr` and `secure_cookies` are both derived from `debug`, so one flag moves them
together. With `reload=`, `apply_live` re-applies them onto `django.conf.settings` after every
reload; `clear_settings_cache()` is required because dmr caches its resolved settings.

`run.py` is the whole check, and the only file that is not production code: it fakes AWS with
[moto](https://github.com/getmoto/moto), makes one request with `debug` on, rotates the secret,
and verifies that validation turns off and the cookie flags turn on.

## Caveats

- **Only re-applied values follow a reload.** `DEBUG`, `INSTALLED_APPS` and `DATABASES` keep
  their startup values; restart for those.
- **Do not call `dature.load()` inside a view.** The config is already in `settings`.
- See [common reload caveats](index.md#common-reload-caveats).

## Related

- [Masking](../basic/masking.md) — how `SecretStr` and name-based masking work
- [Background Reloading](../advanced/reloading.md) — triggers and callbacks
