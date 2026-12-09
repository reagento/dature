---
description: >-
  Use dature with OpenTelemetry: record a span when a config load succeeds or fails, and trace hot reloads from on_reload and on_error.
---

# OpenTelemetry

A broken config is easy to miss: the service starts, then fails somewhere else. A span around
the load, or around a reload, shows in your traces when a config loaded and when it did not.

## Install

```bash
pip install dature opentelemetry-sdk
pip install "dature[aws]"  # only for the dynamic example
```

## Static config

=== "otel_static.py"

    ```python
    --8<-- "docs/recipes_examples/opentelemetry/otel_static.py"
    ```

=== "static.env"

    ```text
    --8<-- "docs/recipes_examples/opentelemetry/sources/static.env"
    ```

`dature.load()` has no hook of its own for the first load, so wrap it in a span. If it raises,
`start_as_current_span` records the exception and sets the status to `ERROR`. dature redacts
values in its errors (`<REDACTED>`), so the exception event never carries the input or a
secret. `tracer` comes from your own `TracerProvider` setup; the file uses an in-memory
exporter so it can check the spans.

## Dynamic config

```python
--8<-- "docs/recipes_examples/opentelemetry/otel_dynamic.py"
```

Reloads do have hooks: `on_reload` receives the new config, `on_error` the exception. Each
records one `config.reload` span, `OK` or `ERROR`. While a source stays broken, `on_error`
fires on every trigger tick, so a long outage means one `ERROR` span per interval. The source
is a faked AWS secret — see [why](index.md#hot-reload-needs-an-outside-change).

## Caveats

- The hooks run on the shared `dature-reload` thread, which has no active trace context, so
  reload spans are separate root traces rather than children of a request.
- See [common reload caveats](index.md#common-reload-caveats).

## Related

- [Prometheus](prometheus.md) — logs and metrics from the same two hooks
- [Debug & Reports](../advanced/debug.md) — `LoadReport` shows which source supplied each value
