---
name: dature-debug
description: Diagnose configuration problems in code that uses the dature library. Use when `dature.load` raises (DatureConfigError, FieldLoadError, MergeConflictError, StrictModeError, EnvVarExpandError, FileNotFoundError), when a config value is missing, wrong, ignored or comes from an unexpected source, when every value shows as <REDACTED>, when an extra such as dature[yaml] seems missing, or when a reloaded or cached config does not update.
license: Apache-2.0
metadata:
  library: dature
---

# Debugging dature configuration

Work from the cheapest check to the most invasive one. Do not guess: dature can show where every value came from.

## 1. Read the error

dature reports **all** problems at once, as an exception group. Each block has the shape:

```text
Config loading errors (1)
  [db.port]  invalid literal for int() with base 10: '<REDACTED>'
   ├── port: <REDACTED>
   │         ^^^^^^^^^^
   └── FILE 'config.yaml', line 2
```

- `[db.port]` — the dataclass field path.
- caret line — the offending value in the source text.
- last line — source kind (`FILE`, `ENV`, `ENV FILE`, `SECRET FILE`, `CLI`, `VAULT`, ...) and the line.
- **`<REDACTED>` is masking, not a bug.** By default (`masking_mode="all"`) every value is hidden, even non-secret ones. Re-run with `masking_mode="none"` on a developer machine to see the real value (`load(..., masking_mode="none")`, `Dature(masking={"masking_mode": "none"})` or `DATURE_MASKING__MASKING_MODE=none`). Never leave it on in shared logs.

| Message / exception | Meaning | First thing to check |
|---------------------|---------|----------------------|
| `Missing required field` | no source supplied a field that has no default | wrong `prefix`, wrong key name, source not in the list, `name_style`/`field_mapping` mismatch |
| `invalid literal for int()` / `Bad string format` / `Expected ...` | value cannot be coerced to the annotated type | the value in the source (use `masking_mode="none"`), a quoted number, an empty env variable |
| custom message from `V...` | a validator rejected the value | the `Annotated` rule on that field |
| `FileNotFoundError` | file path wrong or process started from another directory | absolute path, `config_dirs`, `skip_if_missing=True` for optional files |
| raw parser error (YAML/TOML/JSON) with file and line | the file is syntactically broken | fix the file; `skip_if_broken=True` only if skipping is really intended |
| `'<pkg>' is not installed. Run: pip install 'dature[<extra>]'` | optional dependency missing | install that extra (`yaml`, `json5`, `toml`, `vault`, `aws`, ...) |
| `MergeConflictError` | `strategy="raise_on_conflict"` and two sources disagree | which sources set the same key |
| `FieldGroupError` | only part of a field group was overridden | override all fields of the group from the same source |
| `EnvVarExpandError` / `MissingEnvVarError` | `expand_env_vars="strict"` and `${VAR}` is unset | export the variable or use `${VAR:-default}` |
| `StrictModeError` | `strict="error"` found a key that matches no field | typo in the config key |
| `TypeError` at `load()` | no sources, or a non-`Source` positional argument | call shape: sources first, `schema=` as keyword |
| `ValueError` with `reload=` | function mode, or `cache=timedelta` combined with `reload=` | use decorator mode or `dature.Loader`; `cache=True` |

## 2. Validate and inspect from the shell

If the schema and sources can be named on a command line, this isolates the config from the application:

```bash
dature validate --schema myapp.config:Settings --source 'type=dature.Yaml12Source,file=config.yaml' --source 'type=dature.EnvSource,prefix=APP_'
dature inspect  --schema myapp.config:Settings --source '...' --source '...' --format text --masking-mode none
dature inspect  ... --field db.port
```

`validate` exits `0` (OK), `1` (load failed, error on stderr) or `2` (bad command line). `inspect` prints each source, which source supplied each field, and the merged data. Options that need Python objects (`field_mapping`, `field_merges`, `type_loaders`, callable validators) are not available on the command line — use the in-code report below.

## 3. Ask the loader where a value came from

```py
import dature

config = dature.load(*sources, schema=Config, debug=True, masking_mode="none")
report = dature.load_report(config)
for origin in report.field_origins:
    print(origin.key, origin.value, [(s.source_index, s.source_loader_type, s.source_file) for s in origin.sources])
```

`report.sources` lists every source in order, `report.merged_data` is the dict before it becomes the dataclass. If `load()` itself raised and `debug=True` was passed, the report is attached to the class: `dature.load_report(Config)` (after catching `dature.errors.DatureConfigError`). Without `debug=True` `load_report()` returns `None` and warns.

Debug logging needs no flag: attach a handler to `logging.getLogger("dature")` at level `DEBUG`; every load step is logged (values masked per `masking_mode`).

## 4. Typical causes of "the value is not what I expect"

| Symptom | Likely cause |
|---------|--------------|
| Field keeps its default | key never reached the field: wrong `prefix` (`APP_` vs `APP`), `nested_sep` (`APP_DB__HOST` for a nested `db.host`), key style differs (`name_style`/`field_mapping`), or the source was skipped (`skip_if_missing`/`skip_if_broken`). Run `inspect` / `debug=True`. |
| A typo in a config key is silently ignored | unknown keys are ignored by default; turn on `strict="warn"` or `"error"` |
| Another source wins | `last_wins` is the default: the **last** source overrides. Reorder sources or use `strategy="first_wins"`. In decorator mode explicit constructor arguments beat every source. |
| A list is replaced instead of extended | lists are replaced whole; use `field_merges={F[Config].tags: "append"}` |
| Env var ignored | `prefix` does not match the variable name, or the variable is set after the decorated class was first loaded (cached, see below) |
| Env variable holds JSON but nested flat keys also exist | `nested_resolve_strategy` (`"flat"` default vs `"json"`) decides |
| `${VAR}` stays literal or disappears | `expand_env_vars` mode; write `$$` for a literal `$` |
| YAML value `yes`/`no`/`on` became a bool | `Yaml11Source` semantics; use `Yaml12Source` |
| Config does not change after editing the file | decorator mode caches forever by default (`cache=True`); use `cache=False`, a TTL, or `reload=` (see "Easy-to-miss behaviour" in the `dature` skill). In tests set `DATURE_LOADING__CACHE=false` before importing the app |
| `DATURE_*` setting seems ignored | those variables are read once, at first use; set them before the import |
| Relative `FileContent` path not found | resolved from the working directory, not from the config file |
| mypy: `call-arg` on a decorated class | add `plugins = ["dature.mypy_plugin"]` to the mypy config |

## 5. When it is still unclear

1. Reduce to a minimal reproduction: one dataclass, one source, `debug=True`, `masking_mode="none"`.
2. Read the installed library source: `python -c "import dature, pathlib; print(pathlib.Path(dature.__file__).parent)"`.
3. Check the docs page for the feature: https://dature.readthedocs.io/ (index for LLMs: https://dature.readthedocs.io/llms.txt).
