---
name: dature-debug
description: Diagnose configuration problems in code that uses the dature library. Use when `dature.load` raises (DatureConfigError, FieldLoadError, MergeConflictError, StrictModeError, EnvVarExpandError, FileNotFoundError), when a config value is missing, wrong, ignored or comes from an unexpected source, when every value shows as <REDACTED>, when an extra such as dature[yaml] seems missing, or when a reloaded or cached config does not update.
license: Apache-2.0
metadata:
  library: dature
---

# Debugging dature configuration

Go from the cheapest check to the most invasive one; dature can show where every value came from. Docs base: https://dature.readthedocs.io/en/stable/ (index for LLMs: [llms.txt](https://dature.readthedocs.io/en/stable/llms.txt)).

## 1. Read the error

dature reports **all** problems at once. A block looks like:

```text
  [db.port]  invalid literal for int() with base 10: '<REDACTED>'
   ├── port: <REDACTED>
   └── FILE 'config.yaml', line 2
```

`[db.port]` is the field path, the caret line the offending value, the last line the source (`FILE`, `ENV`, `ENV FILE`, `SECRET FILE`, `CLI`, `VAULT`, ...). **`<REDACTED>` is masking, not a bug**: re-run with `load(..., masking_mode="none")` (or `DATURE_MASKING__MASKING_MODE=none`) on a developer machine, and never leave it on ([masking](https://dature.readthedocs.io/en/stable/basic/masking/index.md)).

| Message / exception | First thing to check |
|---------------------|----------------------|
| `Missing required field` | wrong `prefix`, key name, `name_style`/`field_mapping`; source not in the list |
| `invalid literal for int()`, `Bad string format`, `Expected ...` | the real value (`masking_mode="none"`): quoted number, empty env variable |
| custom message from `V...` | the `Annotated` rule on that field |
| `FileNotFoundError` | absolute path, `config_dirs`, `skip_if_missing=True` for optional files |
| raw YAML/TOML/JSON parser error | the file is broken; `skip_if_broken=True` only if skipping is intended ([skip-behaviors](https://dature.readthedocs.io/en/stable/advanced/skip-behaviors/index.md)) |
| `'<pkg>' is not installed. Run: pip install 'dature[<extra>]'` | install that extra |
| `MergeConflictError` | `strategy="raise_on_conflict"`: which sources set the same key ([strategies](https://dature.readthedocs.io/en/stable/advanced/merge-strategies/index.md)) |
| `FieldGroupError` | override all fields of the group from one source ([field groups](https://dature.readthedocs.io/en/stable/advanced/field-groups/index.md)) |
| `EnvVarExpandError` / `MissingEnvVarError` | `${VAR}` unset under `expand_env_vars="strict"`; use `${VAR:-default}` ([env-expansion](https://dature.readthedocs.io/en/stable/advanced/env-expansion/index.md)) |
| `StrictModeError` | typo: a key matches no field ([strict mode](https://dature.readthedocs.io/en/stable/advanced/strict-mode/index.md)) |
| `TypeError` at `load()` | no sources, or a non-`Source` positional argument; `schema=` is a keyword |
| `ValueError` with `reload=` | function mode, or `cache=timedelta` with `reload=`; use decorator mode or `dature.Loader` |

## 2. Validate and inspect from the shell

```bash
dature validate --schema myapp.config:Settings --source 'type=dature.Yaml12Source,file=config.yaml' --source 'type=dature.EnvSource,prefix=APP_'
dature inspect  --schema myapp.config:Settings --source '...' --format text --masking-mode none [--field db.port]
```

`validate` exits `0` (OK), `1` (load failed), `2` (bad command line). `inspect` shows which source supplied each field. Options that need Python objects (`field_mapping`, `field_merges`, `type_loaders`, callable validators) are not available there. See [CLI](https://dature.readthedocs.io/en/stable/basic/cli/index.md).

## 3. Ask the loader where a value came from

```py
config = dature.load(*sources, schema=Config, debug=True, masking_mode="none")
report = dature.load_report(config)  # report.field_origins, report.sources, report.merged_data
```

If `load()` raised with `debug=True`, use `dature.load_report(Config)` after catching `dature.errors.DatureConfigError`. Without `debug=True` it returns `None`. Debug logging needs no flag: `logging.getLogger("dature")` at `DEBUG`. Details: [debug](https://dature.readthedocs.io/en/stable/advanced/debug/index.md).

## 4. "The value is not what I expect"

| Symptom | Likely cause |
|---------|--------------|
| Field keeps its default | key never reached it: `prefix` (`APP_` vs `APP`), `nested_sep` (`APP_DB__HOST`), `name_style`, or the source was skipped. Run `inspect` / `debug=True` |
| Typo in a config key does nothing | unknown keys are ignored; use `strict="warn"` or `"error"` |
| Another source wins | the **last** source wins; reorder or use `strategy="first_wins"`. Decorator mode: constructor arguments beat all sources |
| List replaced instead of extended | `field_merges={F[Config].tags: "append"}` |
| Env var ignored | `prefix` mismatch, or it was set after the decorated class was first loaded (cached) |
| Env value is JSON but flat keys also exist | `nested_resolve_strategy` ([nested-resolve](https://dature.readthedocs.io/en/stable/advanced/nested-resolve/index.md)) |
| `${VAR}` stays literal or vanishes | `expand_env_vars` mode; `$$` is a literal `$` |
| YAML `yes`/`no`/`on` became a bool | `Yaml11Source`; use `Yaml12Source` |
| Config does not change after editing the file | decorator mode caches forever: `cache=False`, a TTL or `reload=` ([caching](https://dature.readthedocs.io/en/stable/advanced/caching/index.md), [reloading](https://dature.readthedocs.io/en/stable/advanced/reloading/index.md)); in tests set `DATURE_LOADING__CACHE=false` before importing the app |
| `DATURE_*` setting ignored | read once at first use; set before the import ([configure](https://dature.readthedocs.io/en/stable/basic/configure/index.md)) |
| Relative `FileContent` path not found | resolved from the working directory, not the config file |
| mypy `call-arg` on a decorated class | `plugins = ["dature.mypy_plugin"]` |

## 5. Still unclear

Reduce to one dataclass, one source, `debug=True`, `masking_mode="none"`; then read the installed source: `python -c "import dature, pathlib; print(pathlib.Path(dature.__file__).parent)"`.
