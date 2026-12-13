---
description: >-
  The dature console script: inspect a LoadReport for an existing configuration with dature inspect, or validate a schema with dature validate.
---

# CLI

dature ships with a `dature` console script — installed automatically with the package, no extra dependencies. It provides four subcommands:

- [`dature inspect`](#inspect) — print the [LoadReport](../advanced/debug.md) (sources, field origins, merged data) for an existing configuration.
- [`dature validate`](#validate) — load the schema; exit `0` on success, `1` on validation failure, `2` on usage error.
- [`dature generate-defaults`](#generate-defaults) — write a starter config file populated with your schemas' defaults.
- [`dature skills`](#skills) — install, list or remove the [agent skills](agent-skills.md) bundled with dature.

Run `dature --help` for the top-level summary or `dature <command> --help` for per-command flags.

!!! note "Nothing in the CLI is invented"

    Every flag below is a 1-to-1 reflection of an existing Python API:

    - `--schema` → the [`schema`](../api-reference.md#datureload) argument of [`dature.load()`](../api-reference.md#datureload)
    - `--source type=X,k=v,...` → instantiating a [`Source`](../api-reference.md#source) subclass with `k=v` keyword arguments
    - All [global flags](#global-flags) → matching parameters of [`dature.load()`](../api-reference.md#datureload), generated from its signature so they stay in sync automatically

    The only CLI-specific flags are `--field` and `--format` (output filtering and rendering for `inspect`).

## Quick start

A schema module and a JSON config file:

=== "myschema.py"

    ```python
    --8<-- "docs/examples/basic/cli/myschema.py"
    ```

=== "sources/config.json"

    ```json
    --8<-- "docs/examples/basic/cli/sources/config.json"
    ```

Validate the config — exit `0`, prints `OK`:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_quickstart_validate.sh"
    ```

=== "Output"

    ```
    --8<-- "docs/examples/basic/cli/cli_quickstart_validate.stdout"
    ```

Inspect the load report in human-readable form:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_quickstart_inspect_text.sh"
    ```

=== "Output"

    ```
    --8<-- "docs/examples/basic/cli/cli_quickstart_inspect_text.stdout"
    ```

## inspect

Loads the schema with `debug=True`, retrieves the [`LoadReport`](../advanced/debug.md), and prints it.

```
--8<-- "docs/examples/basic/cli/cli_inspect_help.stdout"
```

| Flag | Maps to | Description |
|------|---------|-------------|
| `--field PATH` | *CLI-only* | Filters [`field_origins`](../api-reference.md#loadreport-sourceentry-fieldorigin) and `merged_data` by a dotted path (e.g. `db.port`). Origins matching the path or prefixed by it are shown; merged data is narrowed to the value at that path. |
| `--format {json,text,table}` | *CLI-only* | Output format. `json` (default) is stable and parseable; `text` is human-readable; `table` is a compact boxed view. |

### JSON output

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_inspect_json.sh"
    ```

=== "Output"

    ```json
    --8<-- "docs/examples/basic/cli/cli_inspect_json.stdout"
    ```

### Table output

A compact boxed table showing field origins and their values:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_inspect_table.sh"
    ```

=== "Output"

    ```
    --8<-- "docs/examples/basic/cli/cli_inspect_table.stdout"
    ```


### Field filter

Narrow the report to a single dotted path — `db.port` here resolves to a scalar in `merged_data`:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_inspect_field.sh"
    ```

=== "Output"

    ```json
    --8<-- "docs/examples/basic/cli/cli_inspect_field.stdout"
    ```

## generate-defaults

Writes a starter config file from the defaults of every dataclass your project loads through dature. Keys are spelled the way the loader reads them back, so the file is valid input as-is.

```
--8<-- "docs/examples/basic/cli/cli_generate_defaults_help.stdout"
```

| Flag | Description |
|------|-------------|
| `--schema MODULE:NAME` | Schema module — a file path or a dotted import path — and the attribute inside it. Repeatable. The attribute may be nested (`pkg:Container.Settings`). |
| `--path DIR` | Scan a directory for `dature.load()` calls instead. Every scanned module is imported, so its top-level code runs — use `--exclude` for scripts and tests that have side effects. A module that raises on import is executed a second time with its `load(...)` calls disabled, so its side effects can repeat. Point `--path` at the directory with your configs rather than at the whole project. |
| `--exclude PATTERN` | Directory name or glob to skip while scanning `--path`, in addition to the built-in list (`.venv`, `__pycache__`, `site-packages`, `.git`, `build`, `dist`, `node_modules`, `*.egg-info`, …). Repeatable. |
| `--output FILE` | Destination file. The name and extension select the format — see [Formats](#formats). |
| `--force` | Rewrite an existing output file from scratch instead of [updating it](#updating-an-existing-file). |

`--schema` and `--path` are mutually exclusive and one of them is required.

| Exit code | Meaning |
|-----------|---------|
| `0` | File written. |
| `1` | Generation failed — conflicting values for the same key, a schema that cannot be represented in the chosen format (e.g. root-level keys in INI), a writer dependency missing, or an existing output file that cannot be read in its format (pass `--force` to replace it). |
| `2` | Usage error — unknown extension, or a malformed `--schema` or `--path` value, or a missing class. |

### How it works

The command scans the given modules and looks for three shapes:

- a class decorated with `@dature.load(...)` (the class *is* the schema);
- a `load(..., schema=Settings)` call — anywhere, including inside a function;
- a `Loader(..., schema=Settings)` / `conf.load(..., schema=Settings)` call.

Unloaded dataclasses are skipped — that is the point.

Source options are resolved statically from the call's syntax, so no source is instantiated — nothing is opened and no remote client is constructed. Literals, `F[Schema].field` paths and `Absolute("…")` aliases are understood; anything computed at runtime produces a warning and falls back to bare field names for that option.

Naming options come from the source that reads the same format as `--output`, so an env prefix never leaks into a YAML file; when several such sources disagree, the last one wins (`last_wins`) with a warning.

Nested dataclasses get their own section, default instances included; a field without a default becomes a placeholder — see [Formats](#formats) for how each writer spells it.

A schema with every shape the writer cares about — required and optional fields of several types, and a nested dataclass:

=== "generate_schema.py"

    ```python
    --8<-- "docs/examples/basic/cli/generate_schema.py"
    ```

The `.env` output goes to `.env.example` — see [Formats](#formats) for why that name matters:

=== ".env"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_env.sh"
    ```

    ```text
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_env.stdout"
    ```

=== "JSON"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_json.sh"
    ```

    ```json
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_json.stdout"
    ```

=== "JSON5"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_json5.sh"
    ```

    ```json5
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_json5.stdout"
    ```

=== "YAML"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_yaml.sh"
    ```

    ```yaml
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_yaml.stdout"
    ```

=== "TOML"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_toml.sh"
    ```

    ```toml
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_toml.stdout"
    ```

=== "INI"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_ini.sh"
    ```

    ```ini
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_ini.stdout"
    ```

### Field descriptions (Python 3.14+)

A `dataclasses.field(doc="…")` description becomes a comment above the key. The `doc` parameter exists from Python 3.14; on older interpreters the attribute is simply absent and no description comments are written.

=== "generate_schema_docs.py"

    ```python
    --8<-- "docs/examples/basic/cli/generate_schema_docs.py:example"
    ```

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_docs.sh"
    ```

=== "Output"

    ```text
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_docs.stdout"
    ```

### Formats

| Path | Writer | Required field | Notes |
|------|--------|----------------|-------|
| `.env`, `.env.<name>`, `*.env`, `*.envfile` | built-in | Comment + empty value | Flat `KEY=value`; nesting is joined with `nested_sep` and keys are uppercased. Values are JSON-encoded where a scalar would be ambiguous. |
| `.json` | built-in | `null`, no comment | No comments at all — descriptions are dropped too. |
| `.json5` | `json-five` (extra `[json5]`) | `null` + `// required: <type>` | Comments preserved via the library's own model round-trip. |
| `.yaml`, `.yml` | `ruamel.yaml` (extra `[yaml]`) | `null` + `# required: <type>` | Per-key comments. |
| `.toml` | `toml-rs` (extra `[toml]`) | `""` + `# required: <type>` | `None` becomes `""`, which is how `TomlSource` reads an empty value. The document itself is written by `toml-rs`; comments are inserted after. |
| `.ini`, `.cfg` | `configparser` (stdlib) | Comment + empty value | Keys must live in a section, so an `IniSource` without `prefix` is rejected with a clear message. |
| `.md`, `.markdown` | built-in | `yes` in the `Required` column, empty `Default` | A table of every key: `Key`, `Type`, `Required`, `Default`, `Description`. Keys are named as the environment reads them (`APP_DB__HOST`, with the `prefix` of an env source) when the schema has an env source, and as dotted field paths (`db.host`) otherwise. A `\|` in a value is escaped. |

The env format is matched by file name first: a file named `.env` or starting with `.env.` is env **whatever its suffix** — `.env.local`, `.env.example` and even `.env.json` are all env. Otherwise the suffix decides, so `prod.env` and `app.envfile` are env too. A name like `app.env.local` is not supported: it neither starts with `.env.` nor ends in a known env suffix.

### Markdown table

A `.md` output is a reference of every variable the schemas read — handy for a README or for agreeing on the list with whoever runs the service:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_md.sh"
    ```

=== "Output"

    ```markdown
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_md.stdout"
    ```

### Updating an existing file

Running the command again on a file that is already there **updates it in place** instead of failing or starting over, so values somebody filled in survive a change of the schema:

| In the file | Result |
|-------------|--------|
| A key the schemas still have, **filled** | Kept as it is. |
| A key the schemas still have, **empty** (`null`, `""`, `KEY=`, an empty table cell) | Gets the current default; a field without a default stays a placeholder. |
| A key the schemas now have and the file lacks | Added with its default. |
| A key the schemas no longer have, **empty** | Removed — it was a placeholder. |
| A key the schemas no longer have, **filled** | Kept and reported as `warning: <key>: no longer produced by the schemas but holds a value — kept`. |

`false`, `0` and `[]` count as filled: only a missing value is overwritten, never one somebody chose. A value that merely equals an old default is also filled — the file does not remember where a value came from.

The file is read back in the format its name selects, so it has to be valid for it; an unreadable file is left untouched and the command exits with `1`. Comments you added by hand are not preserved — the file is rewritten from the merged document, like any generated one. The first line of output says `Updated` instead of `Generated` when a file was merged into.

In this example the env file already holds `APP_API_KEY=s3cr3t`, an empty `APP_NAME=`, a stale, empty `APP_OLD_EMPTY=` and `APP_LEGACY_MODE=compat`, which the schema does not have. The empty ones are filled or dropped, `APP_LEGACY_MODE` stays at the end (with a warning on stderr); the schema is `generate_schema.py:Settings` from above:

=== "generate_schema.py"

    ```python
    --8<-- "docs/examples/basic/cli/generate_schema.py"
    ```

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_merge.sh"
    ```

=== "Output"

    ```text
    --8<-- "docs/examples/basic/cli/cli_generate_defaults_merge.stdout"
    ```

Pass `--force` to ignore the existing file and write a fresh one.

## validate

Runs `load(*sources, schema=Schema, ...)` and reports the result via exit code. Use it as the final gate in CI/CD.

```
--8<-- "docs/examples/basic/cli/cli_validate_help.stdout"
```

| Exit code | Meaning |
|-----------|---------|
| `0` | All sources loaded, schema validated — `OK` printed to stdout. |
| `1` | Loading or validation failed (invalid value, missing source file, merge conflict). Full error written to stderr. |
| `2` | Usage error — bad `--schema` import path, malformed `--source` spec, or class that is not a `dature.Source` subclass. |

Two sources merged with `last_wins`:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_validate_two_sources.sh"
    ```

=== "Output"

    ```
    --8<-- "docs/examples/basic/cli/cli_validate_two_sources.stdout"
    ```

When validation fails, the error includes the field path, the offending value, and the source location:

=== "Command"

    ```bash
    --8<-- "docs/examples/basic/cli/cli_validate_fail.sh"
    ```

=== "sources/bad.json"

    ```json
    --8<-- "docs/examples/basic/cli/sources/bad.json"
    ```

=== "stderr (exit 1)"

    ```
    --8<-- "docs/examples/basic/cli/cli_validate_fail.stderr"
    ```

## skills

`dature skills {install,uninstall,list}` manages the [agent skills](agent-skills.md) that ship inside the package. It takes no `--schema` or `--source`.

| Flag | Description |
|------|-------------|
| `--global` | Use your home directory instead of a project. |
| `--target {agents,claude}` | Destination: `.agents/skills` (Codex, Gemini CLI, Copilot, OpenCode, …) or `.claude/skills` (Claude Code). Repeatable; default is both. |
| `--dir DIR` | Project directory. Default: the nearest directory above the current one that holds `.git` or `pyproject.toml`; if there is none, the command fails and asks for `--dir`. |

| Exit code | Meaning |
|-----------|---------|
| `0` | Done. |
| `1` | An entry with the same name exists that dature did not install, or a symlink cannot be created. |
| `2` | Usage error — no project directory found. |

## --source spec

Each `--source` is a serialised constructor call for a [`Source`](../api-reference.md#source) subclass. The CLI parses the spec, imports the class, and calls `Class(**kwargs)`:

```
--source type=<ImportPath>[,key=value][,key=value]...
```

- `type` (required) — import path of a class derived from [`Source`](../api-reference.md#source). Both `dature.JsonSource` and `dature.sources.json_:JsonSource` work.
- Other keys map directly to the constructor's keyword arguments — same names, same semantics. The full set is documented under [`Source`](../api-reference.md#source) (base), [`FileSource`](../api-reference.md#filesourcesource) (file-based), and [`FlatKeySource`](../api-reference.md#flatkeysourcesource) (env-style) plus per-class extras under [Source Classes](../api-reference.md#source-classes). Values are parsed as JSON first (e.g. `skip_if_broken=true` → `True`, `port=8080` → `8080`); strings that aren't valid JSON pass through unchanged.

`--source` is repeatable — order matters and is preserved (relevant for `last_wins`/`first_wins` strategies, see [`strategy`](../api-reference.md#datureload)).

### Built-in source types

| `type=` | Class | Required kwargs |
|---------|-------|-----------------|
| `dature.JsonSource` | [JSON](../introduction.md) | `file=` |
| `dature.Json5Source` | JSON5 (extra `[json5]`) | `file=` |
| `dature.Yaml11Source`, `dature.Yaml12Source` | YAML (extra `[yaml]`) | `file=` |
| `dature.Toml10Source`, `dature.Toml11Source` | TOML (extra `[toml]`) | `file=` |
| `dature.IniSource` | INI | `file=` |
| `dature.EnvSource` | OS environment | — |
| `dature.EnvFileSource` | `.env`-style file | `file=` (default `.env`) |
| `dature.DockerSecretsSource` | `/run/secrets`-style dir | `dir_=` |

User-defined `Source` subclasses work too — pass the full import path.

### Escaping commas and equals signs

Use `\,` and `\=` to keep literal `,` / `=` inside a value:

```python
--8<-- "docs/examples/basic/cli/cli_source_escape.py"
```

## --schema MODULE:ATTR

`MODULE:ATTR` — only the colon separates the two, because the attribute may itself be nested. The module part may be a dotted import path or a file path:

- `myapp.config:Settings` — the module `myapp/config.py`, class `Settings`
- `config.py:Settings` — the same, named by file path
- `myapp:Container.Settings` — a class nested in another class

## Global flags

Same names (`_` → `-`), types and defaults as the matching [`load()`](../api-reference.md#datureload) parameters — the list follows the signature, so a new parameter appears here automatically.

| CLI flag | `load()` parameter | Notes |
|----------|--------------------|-------|
| `--strategy` | [`strategy`](../api-reference.md#datureload) | Choices: `last_wins`, `first_wins`, `first_found`, `raise_on_conflict`. See [Merge Strategies](merging.md#merge-strategies). |
| `--skip-if-broken` | [`skip_if_broken`](../api-reference.md#datureload) | Skip sources that fail to parse. See [Skipping Sources with Parse Errors](../advanced/skip-behaviors.md#skipping-sources-with-parse-errors). |
| `--skip-if-missing` | [`skip_if_missing`](../api-reference.md#datureload) | Skip sources whose file does not exist. See [Skipping Missing Sources](../advanced/skip-behaviors.md#skipping-missing-sources). |
| `--skip-field-if-invalid` | [`skip_field_if_invalid`](../api-reference.md#datureload) | See [Skipping Invalid Fields](../advanced/skip-behaviors.md#skipping-invalid-fields). |
| `--expand-env-vars` | [`expand_env_vars`](../api-reference.md#datureload) | Choices: `disabled`, `default`, `empty`, `strict`. See [ENV Expansion](../advanced/env-expansion.md). |
| `--secret-field-names` | [`secret_field_names`](../api-reference.md#datureload) | Repeatable. See [Masking](masking.md). |
| `--masking-mode` | [`masking_mode`](../api-reference.md#datureload) | Choices: `all`, `secrets_only`, `none`. See [Masking](masking.md). Also affects `inspect` output. |

Per-source overrides for parameters that exist on both `load()` and the [`Source`](../api-reference.md#source) constructor (e.g. [`expand_env_vars`](../api-reference.md#source)) can be passed inside `--source`, e.g. `--source type=...,expand_env_vars=strict`. The Source-level value takes priority — same precedence rules as in code.

## Limitations

The CLI exposes the common case. [`load()`](../api-reference.md#datureload) parameters that require Python objects — [`field_merges`](../api-reference.md#field-merge-strategies), [`field_groups`](../advanced/field-groups.md), [`type_loaders`](../advanced/custom_types.md), callable [`root_validators`](../api-reference.md#root-validator-daturevalidatorsroot), explicit [`field_mapping`](../basic/naming.md) — must be expressed in code. For those, use [`dature.load(...)`](../api-reference.md#datureload) directly. The CLI is intentionally not a substitute for the library.

## Implementation note: dogfooding

The `dature` console script parses its own arguments through [`ArgparseSource`](../advanced/cli/argparse.md) — the very class users instantiate to feed CLI arguments into their own configurations. The dataclass schema that the CLI loads into is built at runtime from the signature of [`load()`](../api-reference.md#datureload) (via `dataclasses.make_dataclass` over `typing.get_type_hints(load)`), so adding or changing a parameter on `load()` is automatically reflected in the CLI without any hand-written wiring. The CLI is not special code: it is dature using itself.
