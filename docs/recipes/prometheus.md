---
description: >-
  Turn dature's on_reload and on_error callbacks into Prometheus metrics: a counter by result and a last-success gauge.
---

# Prometheus

dature exposes no metrics of its own — the reload callbacks are the hook. `on_reload` fires with
the new instance when a reload changed something, `on_error` fires with the exception when it
failed. Keep both fast and never raise from them.

## Install

```bash
pip install "dature[watch]" prometheus-client
```

## Metrics

```python
--8<-- "docs/recipes_examples/prometheus/prometheus_metrics.py"
```

`FileWatchTrigger` reloads when the file changes, so there is nothing to poll; each rewrite of
the file produces exactly one callback. The `Event`s exist only so the file can wait for
callbacks.

- `config_reloads_total{status="ok"|"error"}` counts successful and failed reloads. Two bounded
  label values are enough to alert on either.
- `config_last_reload_timestamp_seconds` only moves on success, so
  `time() - config_last_reload_timestamp_seconds > 3600` means the config stopped arriving.
- A failed reload never replaces the cached config: `AppConfig()` keeps the last good values,
  which is why the error counter is the signal, not the config itself.

## Caveats

- **Use a dedicated `CollectorRegistry`**, so metrics don't collide with the default registry
  when a module is imported twice.
- **Multi-process deployments** keep per-process counters; enable
  [multiprocess mode](https://prometheus.github.io/client_python/multiprocess/) or export from a
  single process.
- **Keep label values bounded** — `status` is one of two literals; an error message or a file
  path would blow up the series count.
- See [common reload caveats](index.md#common-reload-caveats).

## Related

- [Background Reloading](../advanced/reloading.md) — triggers, threading, `stale_on_error`
- [OpenTelemetry](opentelemetry.md) — traces for the same two hooks
