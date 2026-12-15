## 1.8.0

### Features

- Added support for Python 3.15.
- `dature generate-defaults` now writes a Markdown table of every key when `--output` ends in `.md` or `.markdown`: `Key`, `Type`, `Required`, `Default` and `Description` columns, with keys named as the environment reads them (`APP_DB__HOST`) when the schema has an env source and as dotted field paths (`db.host`) otherwise. An output file that already exists is now updated in place instead of being refused: keys the schemas still have keep their filled values, empty ones get the current default, new keys are added, and keys the schemas no longer have are removed when empty or kept with a warning when filled. `--force` now means "rewrite from scratch" and no longer a prerequisite for writing over a file; the exit code `2` for an existing file is gone, and an existing file that cannot be parsed in its format exits with `1` and is left untouched.
- dature now bundles three agent skills (`dature`, `dature-debug`, `dature-migrate`) for AI coding assistants. `dature skills install` links them into `.agents/skills` (Codex, Gemini CLI, Copilot, OpenCode) and `.claude/skills` (Claude Code) of a project or, with `--global`, of your home directory; `dature skills list` shows their state and `dature skills uninstall` removes them.

### Bugfixes

- Fix the `Dependabot auto-merge`, `Labeler` and `Event Notifier` CI workflows failing on `pull_request_target`: GitHub now blocks this event in public repositories by default, so an Actions policy that allows `pull_request_target` and `issues` for these three workflows was added in the repository settings.
- Fixed `JsonSource` error locations on Python 3.15, where the stdlib JSON decoder passes an extra argument to `parse_array`: arrays raised `TypeError` while building the line map, which hid field-path errors for any config containing a list.
- Mask the value of any field that fails to load, in every masking mode. Error messages used to keep the raw value for types whose loader raised a plain exception — `float`, `date`, `datetime`, `time`, `ipaddress` types and user `type_loaders` — even under `masking_mode="all"`.
- `FieldGroupError` now shows where each field of a partially overridden group comes from: the file, the line number and the line itself with a caret under the value, instead of only the source repr. Fields from the same column (`changed` / `unchanged`) are listed one per entry, each with its own location. Secret values are masked as in other errors.

### Docs

- Add a **Recipes** section with integration guides for dishka, FastAPI, Litestar, Django Modern REST, Celery, FastStream, Huey, Alembic, pytest, pre-commit/CI, OpenTelemetry and Prometheus. Every Python example is run in CI from `docs/recipes_examples/`.
- Clarify in the Background Reloading docs that `on_reload`/`on_error` are optional notifications and that the `threading.Event` in the examples only waits for the reload to happen, so applications don't need it.
- Correct capability claims in the comparison pages and identify benchmark results as a dated, historical snapshot.

### Refactoring

- Removed dature's own workaround for the adaptix `linecache` leak (adaptix#461), including `RetortCache.ephemeral_compilation` and the private compiler subclasses in `dature.providers`. The leak is fixed upstream in adaptix 3.0.0b13, which dature requires.

### Misc

- CI: integration tests now run on every supported Python version; the version matrix is derived from the `Programming Language :: Python :: 3.X` classifiers in `pyproject.toml`.


## 1.7.0

### Features

- Added the `FileContent` field type: a path to an existing file that exposes the file's `path` and lazily read `data`. `FileContent[str]` (the default) reads text, `FileContent[bytes]` reads bytes, and `Annotated[FileContent, FileOptions(...)]` configures `encoding`, `strip` and `cache_data`. Only the existence of the file is checked while loading.
- Added the `dature generate-defaults` command: it scans a project for dataclasses actually loaded through `dature` (`@load(...)`, `load(..., schema=...)`, `Loader(...)`, `Dature().load(...)`) and writes a starter config file with their defaults. Schemas come from `--schema path/to/module.py:Settings` (repeatable; only the named schemas are written, even if the module loads others) or from `--path DIR`, which scans a directory for `dature.load()` calls; `--exclude PATTERN` (repeatable) skips further directories while scanning, on top of the built-in list (`.venv`, `__pycache__`, `site-packages`, …). Keys are generated the way the loader reads them, honouring `prefix`, `field_mapping` aliases (including nested and `Absolute`), `name_style` and `nested_sep`; the output format follows `--output` (`env`, `json`, `json5`, `yaml`, `toml`, `ini`). Fields without a default are written as a placeholder with a `required: <type>` comment, and `dataclasses.field(doc=...)` text becomes a comment above the key (on Python 3.14+, the first version where `field()` accepts `doc`). A YAML comment for a nested key is indented to the key's depth. The generated file's header names the schema module exactly as it was given to `--schema` (`src/app/config.py:30`, or `myapp.config:30` for a dotted reference) rather than only its file name.

### Bugfixes

- With `cache_engine=False` (the default), compiled adaptix loaders are no longer kept in `linecache` and no longer get a unique filename on every call, removing per-call allocation churn and periodic resizes of the process-wide `linecache.cache`.
- `FileWatchTrigger.stop()` now detaches its handler from the watchdog observer and unschedules the watch once no other trigger uses it, so per-directory emitter threads (and their directory handles on Windows) are no longer leaked after a `Loader` stops reloading.

### Docs

- Added the Google Search Console verification file to the docs so the documentation site can be indexed and its sitemap submitted.
- Improved the `FileContent` example: now uses `dature.load()` with `JsonSource`, shows absolute file paths in config, and pre-creates the data file in `sources/` directory.

### Removals

- `--schema` now accepts only `module:attr`. The `module.Attr` spelling, previously taken by `dature inspect` and `dature validate`, is rejected as a usage error: a dot is ambiguous because the attribute may itself be nested (`pkg:Container.Settings`).


## 1.6.4

### Bugfixes

- Fixed `Expected Mapping, got str` for `SecretStr`, `PaymentCardNumber`, `ByteSize` and custom-loader types when another field has an `Annotated` validator.


## 1.6.3

### Features

- `LoadReport.field_origins` now lists every source that contributed to a field merged via `field_merges`. Custom strategies can narrow the list by returning `FieldMergeResult(value, contributors)`.

### Bugfixes

- `FieldOrigin.value` for fields merged via `field_merges` is now the final merged value instead of the last source's value.

### Docs

- Documentation: listed all optional extras on the home page, described `strict`, `shared_read` and the class-level `format_name`, `location_label`, `config_group`, `root_validators` attributes in the introduction, removed Vault and Consul from the supported types matrix, moved the TypedDict examples into tabs, and fixed several rendering and example issues.

### Removals

- `FieldOrigin.source_index`, `source_file` and `source_loader_type` are replaced by `FieldOrigin.sources` (a tuple of `FieldSource`). Built-in field merge strategies now return `FieldMergeResult`; use `.value` when calling them directly.


## 1.6.2

### Features

- Added `TypedDict` support for PEP 728 (`typing_extensions.TypedDict` and, on Python 3.15+, `typing.TypedDict`): `extra_items=T` and `closed=False` keep keys that are not declared in the TypedDict (`extra_items` values are loaded as `T`), `closed=True` rejects them with an `Unknown field(s)` error, and a TypedDict without these options keeps dropping them. `typing_extensions.TypedDict` is now recognised the same way as the standard-library one.

### Docs

- Expanded the README with a readable-error example (file, line and caret under the value), a list-merge example using `field_merges`, a `debug=True` / `load_report` example and a "Why dature?" section linking the comparison pages, and listed `first_found` among the merge strategies. Added `CONTRIBUTING.md`, issue and pull request templates, and more PyPI keywords.

### Refactoring

- Moved every adaptix provider dature adds to a recipe into a dedicated `dature/providers/` subpackage: `compiler.py` (tracking compiler and `TrackingModelLoaderProvider`), `model.py` (dataclass shape providers), `skip.py` (`skip_field_if_invalid`), `typed_dict.py` (TypedDict support), `alias.py` and `recipe.py` (recipes and precomputed retorts). Previously these lived in `skip_field_provider.py`, `typed_dict.py`, `expansion/alias_provider.py` and `loading/retort.py`, which mixed provider definitions with orchestration. The modules were private, so no public API changed.


## 1.6.1

### Bugfixes

- A nested dataclass field without a default whose own fields all have defaults is now built from those defaults when its key is absent from the source, instead of failing with `Missing required field`.

### Docs

- Linked source classes in the supported-formats table to their documentation, added `ArgparseSource` to it, and fixed the "vs pydantic-settings" comparison, which wrongly stated that dature has no application CLI parsing.


## 1.6.0

### Features

- Added `Source(shared_read=...)` — an opt-in `bool | timedelta` cache around a source's raw `_load()`/`_fetch()` result, keyed by the source's own resource identity (resolved file path, or `remote_address()` for remote sources). Two `Source.replace(...)` clones that only differ in `prefix=` (or other post-read fields) share one cached read instead of hitting the same file or remote secret store twice — useful for binding several independent dataclasses to different sections of one config source. Also added `Source.replace(**overrides)`, a discoverable wrapper over `dataclasses.replace()` that additionally preserves cascade provenance.
- `Source(shared_read=timedelta(...))` now proactively frees its cached raw-read result via a one-shot background timer once the TTL elapses, instead of only clearing it lazily on the next read. This avoids holding a stale or large document in memory indefinitely for a shared source that's read once and never touched again. `shared_read=True` is unaffected since it never expires.

### Bugfixes

- Fixed `AzureAppConfigSource` corrupting string values inside settings with `content_type=application/json` (e.g. an intentional JSON string `"123"` was silently turned into the integer `123`) when the store's global `decode` mode is `"utf-8"`.
- Fixed `IniSource` silently returning no data when `prefix` contains a dot and matches a literal section name (e.g. `prefix="app.db"` with a `[app.db]` section) — the section is now nested to match how `prefix` navigation expects it.
- Fixed a secret leak in error messages for invalid `Literal`/enum values (`BadVariantLoadError`): masking used to compare `str(value)` against a message built from `repr(value)`, so a secret containing `\n`/`\t`/`\\` slipped through unmasked. The value is now masked before it is rendered.
- `ByteSize(-5)` (constructed from an `int`) now raises `ValueError` instead of silently accepting a negative size, matching the string form (`ByteSize("-5B")`), which already rejected negative values.
- `field_merges` combined with `strategy="first_found"` now logs a warning explaining that only one source is ever read, so merge strategies like `"append"`/`"prepend"` never actually combine values — previously this was a silent no-op.
- `field_merges` no longer silently drops the aggregated value when another source overrides an intermediate path segment with an incompatible value (e.g. a whole subtree overridden with `None`). This now raises a clear `DatureConfigError` instead of leaving the field unset with no diagnostic.

### Docs

- Linked https://github.com/reagento/adaptix/issues/461 (the upstream `linecache` leak) from the
  `RetortCache.evict_generated_sources` and `_TrackingCompiler` docstrings that describe the
  workaround.
- Migrated the documentation site from `mkdocs-material` to `mkdocs-shadcn`, including a matching
  rewrite of the brand palette, pixel-font headings, syntax highlighting, mermaid diagrams (with a
  click-to-zoom lightbox), the Read the Docs version selector, and the SEO/JSON-LD head content for
  the new theme's template structure.

### Removals

- Removed the deprecated `search_system_paths` and `system_config_dirs` parameters (on `Dature(loading=...)`, `load()`, `Loader`, and file sources). Use `config_dirs` instead: `config_dirs=()` replaces `search_system_paths=False`, and `config_dirs=...` replaces `system_config_dirs=...`.


## 1.5.0

### Features

- Added `reload=` — a background trigger that periodically reloads a config in place and keeps
  the cache up to date, without restarting the process. Two triggers ship out of the box:
  `FixedIntervalTrigger` (unconditional reload on a fixed cadence) and `FileWatchTrigger` (reload
  when a watched file changes, requiring the optional `watchdog` package). Both accept `scheduler=`
  to run on a dedicated thread instead of the shared process-wide default.
  `on_reload=`/`on_error=` callbacks observe successful and failed reloads; a failed reload never
  replaces the currently cached config (see `stale_on_error`). `reload=` is mutually exclusive with
  `cache=timedelta(...)` and has no effect in function mode (`dature.load(...)` without a `Loader`
  kept around) — both raise `ValueError`. Custom triggers can be written directly against
  `ReloadTriggerProtocol` without subclassing anything. See the new "Background Reloading" docs page.

### Bugfixes

- A `$$` in a config *data* value immediately before `{@` (e.g. `$${@tag.key}`) no longer leaks
  through unresolved as `$${@tag.key}`. Env-var expansion preserved that `$$` unconditionally so a
  second, cross-source-ref expansion pass could collapse it to a literal `$` — but data values never
  get that second pass, only a source's own constructor arguments and `when=` conditions do. Config
  data values now always collapse `$$` to `$`, matching the documented, unconditional escaping
  behaviour and the fact that `${@tag.key}` is not interpolated in data values at all, so no escaping
  was ever needed there in the first place. Escaping in source constructor arguments (e.g.
  `JsonSource(path="$${@env.foo}")`) is unaffected.
- A cross-source reference (`${@tag.key}`) substituted into another source's init field
  (`file=`, `dir_=`, a remote source's host/path/…) surfaced in cleartext in the debug report
  (`SourceEntry.file_path` / `FieldOrigin.source_file`), error messages, and `repr()`, even when
  `key` looked like a secret (e.g. `${@vault.db_password}`) — masking only ever covered
  structured document data, never a source's own init-field values. `masking_mode="none"` was
  also ignored for this case, redacting even when masking was explicitly disabled.

  Every source now records `(raw, masked)` pairs for substituted values whose ref matched the
  secret-name heuristic, masking each with the effective `MaskingConfig` (`mask`,
  `visible_prefix`, `visible_suffix`) — the same rule already used for schema-field masking, and
  respecting `masking_mode`. Display surfaces (file paths in reports, error locations, `repr()`,
  remote addresses) redact only the secret substring, e.g. `/cfg/<REDACTED>.json` instead of
  losing the whole path — the real value is still used to do the source's job (e.g. open the
  file), only its display is affected.
- A missing environment variable inside a `${VAR:-fallback}` fallback (e.g. `${A:-$B}` with both
  `A` and `B` unset) in `"strict"` mode used to raise immediately from a throwaway sub-expander
  instead of being collected like every other missing variable. This meant `expand_string_collect`
  raised despite its documented "without raising" contract, `field_path` on the resulting error was
  lost (rendered as `[<root>]` instead of the actual field), sibling fields with their own missing
  variables were never reported, and `config_dirs` entries using this fallback shape (e.g. the
  default `${XDG_CONFIG_HOME:-$HOME/.config}`) could crash `find_config` instead of being skipped
  with a warning as documented. The fallback is now resolved by the same expander as the rest of the
  string, so its errors are collected and attributed correctly.
- A missing environment variable inside a list element (e.g. `hosts: ["ok", "$MISSING"]`) now
  reports `field_path` as `["hosts", "1"]` instead of `["hosts"]`, so `expand_env_vars="strict"`
  errors point at the offending list index rather than the whole list.
- All remote sources (Vault, Consul, etcd, SSM, Secrets Manager, Azure App Configuration,
  Azure Key Vault, GCP Secret Manager) now close their network client after each `_fetch()`,
  including when it raises. Previously only `ZooKeeperSource` did this — the other eight built a
  fresh HTTP/gRPC client on every fetch and never released it, so a background `reload=` trigger
  (added in 1.4) would leak a client, and its underlying connection, on every tick for the lifetime
  of the process.
- With `cache_engine=False` (the default), every `load()` call compiled a fresh `adaptix` `Retort`
  from scratch and discarded it, but `adaptix`'s codegen unconditionally left the compiled source
  of each loader behind in Python's process-global `linecache.cache` for traceback readability,
  never evicting it. A `Loader` (or `@load(...)`-decorated class) called repeatedly with
  `cache=False` would grow that cache without bound for the life of the process. `RetortCache` now
  purges the `linecache` entries it registered once each `load()` call finishes using them, whenever
  `cache_engine` is disabled.
- `GcpSecretManagerSource` and `AzureKeyVaultSource` list mode (`name="*"`) fetches every listed
  secret one by one after the initial listing call. If a secret was deleted or became inaccessible
  in the window between listing and fetching, the "secret not found" error aborted the whole load,
  even though every other secret fetched fine.

  Fetching an individual secret in list mode now catches that not-found error, logs a warning
  naming the skipped secret, and continues with the rest — a single missing secret no longer fails
  the entire source. Fetching still happens sequentially (no added concurrency); auth failures and
  other errors from the listing call itself still abort the load as before.

### Docs

- Refreshed the numbers in `docs/comparison/benchmarks.md` against a hardened benchmark harness:
  `benchmarks/_common.py`'s `run_bench` now warms up each callable before timing (a dature build's
  first call pays ~35x a steady-state call for adaptix's lazy init and the one-time config
  bootstrap) and reports `min` instead of `mean` across repeats; `benchmarks/bench_import.py`
  discards one untimed sample per fresh venv before measuring. Previous runs could read up to 2x
  higher purely from that noise, not from an actual dature slowdown. ([#refresh-benchmark-numbers](https://github.com/reagento/dature/issues/refresh-benchmark-numbers))
- Documented that `ArgparseSource` is the one source that does not translate its own errors
  into a readable, field-path-carrying exception: a missing required CLI argument raises
  `SystemExit` straight out of `parser.parse_args()` instead, matching normal CLI behavior. No
  behavior change — `SourceProtocol.load_raw()` and `ArgparseSource`'s docstring now say so
  explicitly.

### Refactoring

- `ConsulSource`, `EtcdSource`, `ZookeeperSource`, and `AwsSsmSource` shared an identical
  `match self.decode: case "raw"/"utf-8"/"json"` block in `format_loaders()`, copied byte for byte
  across all four. Extracted into `RemoteSource._decode_mode_loaders()`. Fixing the duplication
  surfaced an unexplained gap: `AwsSsmSource` only supported `"utf-8"`/`"json"`, missing the `"raw"`
  mode the other three had. `AwsSsmSource` now also accepts `decode="raw"` for parity — a
  backward-compatible addition, existing behavior for `"utf-8"`/`"json"` is unchanged.
- `dature.expansion.env_expand` merges the two parallel `$VAR`/`${VAR}`/`%VAR%` expanders that
  previously existed side by side — one for `"default"` mode, one for `"empty"`/`"strict"` — into a
  single `_EnvExpander`. They differed only in what to do when a variable is missing; that policy is
  now one method (`_on_missing`) instead of duplicated regex-callback bodies. No observable behavior
  changes.
- `deep_merge_last_wins` and `deep_merge_first_wins` (`merging/deep_merge.py`) differed only in their
  base case (`return override` vs. `return base`). Merged into a single `_deep_merge` helper
  parameterized by `last_wins`, so a future change to the recursive merge logic (e.g. list handling)
  can't be applied to one copy and forgotten in the other. Also documented in the new helper's
  docstring that lists are always replaced wholesale by `override`, never merged element-wise — that
  was true before and remains unchanged. No observable behavior change.
- `loading/merge.py` repeated the same "attach load report → enrich skipped-field errors → raise"
  sequence by hand at five raise sites across `_run_field_passes`, `_raise_enriched_root_error`, and
  `_finalize_load`. Moved it into `_FinalizeCtx.raise_with()`, the state object each of those
  functions already threads through, so the sequence lives in one place. No observable behavior
  change.

### Removals

- Removed `dature.configure()`, deprecated since 1.3 with removal announced for 1.5. Migrate to
  `dature.Dature(...)`, which accepts the same option groups (`vault=`, `masking=`, `loading=`, ...).
  The process-wide override is gone along with it — `DATURE_*` environment variables are now the
  only way to set configuration for the whole process.

### Misc

- Added `tests/memory/`, a regression suite around every public form of `load()` (function mode,
  `@load(...)`, `Loader.load`, `Dature().load`, `Dature().loader`) that fails if repeated loads
  retain live objects or process memory. Marked `memory` and excluded from the main test matrix —
  it runs in its own CI job instead.


## 1.4.0

### Features

- Added `"connection_string"` to the default `MaskingConfig.secret_field_names`, so `AzureAppConfigSource.connection_string` is masked in error messages and logs by default.
- Added `AzureAppConfigSource` (`dature[azure-appconfig]`) to load configuration from Azure App Configuration key-value stores, with support for `key_filter`/`label_filter` scoping, service principal or custom `credential` authentication, JSON content-type detection, and a `request_options` field for forwarding extra kwargs (e.g. `enforce_https`) to the SDK's list call.
- Added `AzureKeyVaultSource` (`dature[azure-keyvault]`) to load secrets from Azure Key Vault, either as a single JSON document (`name=...`) or by listing and nesting every secret in the vault.
- Added `GcpSecretManagerSource` (`dature[gcp]`) to load secrets from Google Cloud Secret Manager, either as a single JSON document (`name=...`) or by listing and nesting every matching secret, with server-side filtering by name prefix or labels.
- Added `ZookeeperSource` (`dature[zookeeper]`) to load configuration from Apache ZooKeeper znodes, with recursive tree reads, ensemble `hosts` given as a string or a list, digest/SASL auth, session and connection timeouts, and `utf-8` / `json` / `raw` value decoding.
- Added `config_dirs` to `load()`, `Loader`, and `Dature` — previously the automatic config-file search directories could only be set per-`Source` or via `Dature(loading={...})`/`DATURE_LOADING__CONFIG_DIRS`, with no way to reach them from `load()` directly. Follows the usual source > load > config precedence, same as `strict`.
- Added `strict="off" | "warn" | "error"` to `load()`, `Loader`, `Dature`, and per-`Source` (with a `DATURE_LOADING__STRICT` env var / `LoadingConfig.strict` default, and source > load > config precedence). After a successful load, compares the keys each source actually contributed against the schema — accounting for `NameStyle` variants and `field_mapping` aliases, and scanning through `list`/`dict`/`tuple` containers into nested dataclasses — and reports any unmatched key as a warning or a `StrictModeError`, with the source's file and line location. `EnvSource` warns when strict mode is on without a `prefix`, since without one every process environment variable is a candidate key. The number of unknown-key blocks shown is capped by `error_display.max_errors`, independent of `max_visible_lines` (how many lines of source content one block shows); beyond the cap, a note gives the true total.
- `error_display.max_errors` (`DATURE_ERROR_DISPLAY__MAX_ERRORS`) now caps every dature exception group, not just strict mode's unknown-key errors: validation failures, merge conflicts, field-group violations, env-var expansion errors, and cross-source reference errors are all capped at `max_errors` blocks, with an `... and N more <kind> (M total)` note for the rest. Previously only strict mode honored this setting — a schema with many invalid fields, for example, would print every one of them.

### Bugfixes

- A dataclass field whose `default_factory` requires arguments (e.g. `tg: TgConfig = field(default_factory=TgConfig)` where `TgConfig` has required fields) can never actually be filled in by that default, so it is now treated as required — exactly like the same field declared without `default_factory`. An absent (or only partially filled) section now raises the normal "missing required field" error for every missing subfield, enriched with which `default_factory` could not help, instead of letting a bare `TypeError` from the factory call leak out. This also fixes an existing gap where only the first missing subfield of a partially-filled section was reported — every missing subfield, and any unrelated validator failures elsewhere in the schema, are now reported together.
- Fixed a pre-existing bug, unrelated to `default_factory`, where adding any field validator to a schema broke loading a valid config whose fields were split across multiple sources: a nested section not itself targeted by a validator was still constructed as a real instance from each source's partial raw data during the per-source field pass, so a subfield present only in another source was reported as missing. Only the specific nested dataclass types a validator is directly attached to (via `Annotated[...]` on the field or one of its ancestors) are still constructed for real during the field pass; every other nested section can again be freely split across sources. Sections a validator directly targets remain unsplittable across sources, since the validator needs a real instance rather than a partial dict.
- Remote sources (`ConsulSource`, `EtcdSource`, `AwsSsmSource`, `AzureAppConfigSource`, `AzureKeyVaultSource`) no longer JSON-infer scalars above the schema root. Previously, string values were type-inferred before `prefix` navigated into the schema subtree, so any field below the document root (the normal case for Azure App Config/Key Vault key namespacing, and for Consul/etcd/SSM when `prefix` doesn't match the fetch path) could be silently corrupted — e.g. `Decimal`/long numeric strings narrowed to lossy floats, or strings starting with `[`/`{` mis-parsed as JSON.
- When a field validator targeted a section directly (e.g. `Annotated[TgConfig, V.check(...)]`), that section was constructed for real from each source's own partial data during the field pass. A nested field with an un-callable `default_factory` (e.g. `proxy: ProxyConfig = field(default_factory=ProxyConfig)` where `ProxyConfig` requires arguments) then leaked a bare `TypeError` (e.g. `ProxyConfig.__init__() missing 2 required positional arguments: 'url' and 'port'`) under the wrong field path instead of a normal, readable "Missing required field" error. Such fields are now treated as required during the field pass too, so their absence is reported like any other missing field.
- `DockerSecretsSource.__post_init__` now chains to `super().__post_init__()`. Previously it skipped the base class's validation of `when=`, so `DockerSecretsSource(dir_=..., when="not-a-condition")` silently accepted an invalid value instead of raising `TypeError` like every other source.
- `config_dirs` (formerly `system_config_dirs`) now accepts a single `str`/`Path`, not only an iterable — `config_dirs="/etc/myapp"` previously iterated the string character-by-character (since `str` is itself `Iterable[str]`), silently turning it into a search over one-letter directory names. This applies both to the flat form and to each per-platform mapping value.
- `repr(source)` no longer shows fields the load/config cascade filled in — only what the caller actually set on the source. Previously, any optional field left `None` on a source (e.g. `EnvSource(prefix="APP_")`) picked up `load()`/`config` defaults (`expand_env_vars`, `nested_resolve_strategy`, `strict`, …) before `__repr__` ran, so those cascade-filled values leaked into user-facing error messages (`"Config value '...' was unused (from EnvSource(expand_env_vars='default', ...))"`) even though the caller never wrote them. `strict` had a one-off `repr=False` band-aid for its own symptom; it's now a normal, visible field like the rest.

### Docs

- Added static type assertions (`typing.assert_type`) for the public API — `load()` overloads, `Loader`/decorator mode, `V` validators, `F`/`Absolute` field paths — and a regression test for the mypy plugin's `call-overload` behavior. Fixed a `README.md` Quick Start example that passed `schema` positionally, which mypy rejects since `schema` is keyword-only.
- Added the missing `advanced/remote/ssm.md` and `advanced/remote/secrets_manager.md` pages, plus the two new Azure remote source pages, to the `llmstxt` plugin's file list.
- Fixed the search-order list in `docs/advanced/config-search.md` rendering as a flat `1.`–`7.` list instead of `1/2/3` with nested sub-bullets — the nested bullets needed 4-space indentation, not 3, for this project's Markdown renderer to keep them nested.
- Updated README to list all supported sources (Consul, etcd, AWS SSM, AWS Secrets Manager) and key features (CLI, cross-source refs, conditional sources).

### Refactoring

- Extracted the flat-key nesting logic duplicated across `AwsSsmSource`, `ConsulSource`, and `EtcdSource` into `RemoteSource._nest_flat_keys`, and migrated all three onto it, removing their private `_build_nested` methods. `AzureAppConfigSource` and `AzureKeyVaultSource` use the same helper.
- Replaced the `Source.unscoped_key_space` class flag with polymorphism: `EnvSource` now overrides `on_prepared` to warn about strict mode without a prefix, and `EnvFileSource` overrides it back to a no-op. No behavior change; `unscoped_key_space` is no longer part of the `Source` surface, so any code that read it directly should switch to checking `on_prepared` behavior instead.

### Removals

- `system_config_dirs` is renamed to `config_dirs` (the `system_` prefix was misleading — the list also holds user directories like `~/.config`), and `search_system_paths` is deprecated in favor of expressing "don't search" directly through `config_dirs=()`/`[]`/`{}`. Both old names still work but emit a `DeprecationWarning` and are removed in dature 1.6.

### Misc

- Split the single `integration-tests` CI job into one job per integration (Vault, Consul, etcd, AWS, Azure App Config, Azure Key Vault), declared in `[tool.dature.ci.integration-jobs]` in `pyproject.toml`. A new integration must add a matching entry there; CI fails loudly if a `tests/integration/sources/` directory isn't declared.


## 1.3.0

### Features

- Add `stale_on_error: Literal["keep", "raise", "retry"]` to `Loader`/`dature.load()` (function-mode
  only via `configure()`/`Loader`) and to `configure(loading={...})`/`DATURE_LOADING__STALE_ON_ERROR`,
  controlling what happens when a cached config's TTL expires and the reload fails: `"keep"` returns
  the previously loaded config and restarts the TTL window, `"retry"` returns it without restarting
  the window so the next call retries the reload, and `"raise"` propagates the error as before.

  **Breaking change:** the default is now `"keep"` — a reload failure after a live TTL cache used to
  always raise; it now silently falls back to the last successfully loaded config (with a
  `logging.WARNING`) unless `stale_on_error="raise"` is set explicitly or globally via `configure()`.
- Added `dature.Dature` — an explicit, immutable configuration instance that replaces the global `configure()` call.

  `Dature(masking={...}, error_display={...}, vault={...}, ...)` accepts all `DatureConfig` groups and merges them on top of the process-wide `DATURE_*`-derived defaults.
  Each instance is fully independent: multiple instances with different settings coexist without affecting each other or the process-wide defaults.

  ```python
  conf = dature.Dature(vault={"host": "vault.internal"})

  # Function mode
  result = conf.load(dature.VaultSource(path="secrets"), schema=Settings)


  # Decorator mode (config binds at decoration/import time)
  @conf.load(dature.VaultSource(path="secrets"))
  @dataclass
  class Settings:
      host: str
      port: int


  # Build a reusable Loader with caching
  loader = conf.loader(dature.VaultSource(path="secrets"), schema=Settings)
  ```

  `dature.load(...)` is unchanged and continues to work as the default entry point.

  `Dature.replace(**groups)` creates a new instance with individual groups overridden, inheriting all other groups from the current instance.

  `error_display` (`max_visible_lines`, `max_line_length`) is overridable per instance the same way every other config group is, closing the last env-only group:

  ```python
  narrow = dature.Dature(error_display={"max_line_length": 40})
  wide = dature.Dature(error_display={"max_line_length": 200})
  ```

  Two instances loading the same broken config now render the same failure differently, and the override survives across `except*`-caught exception groups (the underlying `FieldLoadError`/`MergeConflictFieldError`/`MissingEnvVarError` leaves each carry their own `ErrorDisplayConfig`). `error_display` is now visible in `repr(Dature(...))` alongside the other groups. Omitting `error_display` inherits the process-wide `DATURE_ERROR_DISPLAY__*`-derived default, unchanged from before.

  `dature.configure()` is now deprecated and will be removed in **dature 1.5**. Migrate to `dature.Dature(...)`, which accepts the same option groups and merges them on top of the `DATURE_*` environment defaults:

  ```python
  # Before
  dature.configure(vault={"host": "vault.internal"})
  result = dature.load(VaultSource(path="secrets"), schema=Settings)

  # After
  conf = dature.Dature(vault={"host": "vault.internal"})
  result = conf.load(VaultSource(path="secrets"), schema=Settings)
  ```

  Calling `configure()` emits a `DeprecationWarning` with migration instructions. The `dature.load()` free function is unchanged.

### Bugfixes

- Bugs in already-released code, surfaced by the config-deglobalization refactor (`changes/+config-deglobalization.refactor.md`):

  - Fixed `error_display.max_line_length` values of 3 or less producing a rendered line *longer* than the original — `line[: max_length - 3] + "..."` underflowed into a negative slice (e.g. `max_line_length=1` turned `"hello"` into `"hel..."`, 6 characters instead of 5). Widths of 3 or less now truncate to `max_length` characters with no `"..."` marker instead of slicing negative.
  - Fixed `build_secret_paths()`'s internal cache key: it was keyed only on `(dataclass_type, extra_patterns)` while also reading `secret_field_names` from the ambient config inside the cached function body, so changing `secret_field_names` after the first load for a given dataclass silently kept returning stale secret paths. The full pattern set is now part of the cache key.
  - `Loader` unconditionally merged the deprecated `configure(type_loaders=...)` global into every load, so an independent `Dature()` instance incorrectly inherited type loaders installed via `configure()`. Legacy type loaders are now merged only for the free-function `dature.load(...)` API (`dispatch()` in `main.py`), never for `Dature.load()`/`Dature.loader()`.
  - `configure()`'s read-modify-write of the process-wide override (`resolve_config()` → merge groups → write `legacy.override`/`legacy.type_loaders`) had no synchronization, so two concurrent `configure()` calls updating different groups could clobber each other. Restored a lock around that critical section.
  - `Dature(type_loaders=...)` and `replace(type_loaders=...)` stored the caller's dict by reference, so mutating it after construction silently changed the instance's behavior despite `Dature` being documented as immutable. `type_loaders` is now copied on construction.
  - `LoadingConfig.system_config_dirs`'s shared default was a plain, mutable dict cached process-wide by `default_config()`, so mutating it through one `Dature()` instance leaked into every other instance. The default is now a frozen `MappingProxyType`, and `merge_group()` defensively copies any mapping-valued override so a caller-supplied dict can't be mutated out from under an already-built config.
  - `mask_env_line()` ignored `masking_mode="none"`, still masking plain `key=value` lines and secret-named keys in structured lines. It now short-circuits and returns the line unmodified in `"none"` mode, matching `mask_json_value()` and `mask_field_origins()`. `is_secret_path()` had the same gap: it still returned `True` for an explicitly declared `secret_paths` entry in `"none"` mode, so error locations kept dropping `env_var_value` and debug logs kept masking secret fields even with masking fully disabled. `"none"` now short-circuits to `False` there too.

### Refactoring

- Internal refactor removing ambient process-global config reads throughout the loading and masking pipeline, in preparation for per-instance `Dature(...)` overrides:

  - The effective `DatureConfig` is now threaded explicitly from `Loader` down through the entire loading and masking pipeline (`MergeConfig`, `LoadCtx`, `ErrorContext`, `build_error_ctx`, `load_single`, `build_revalidation`, `mask_json_value`, `mask_value`, `is_random_string`, `is_secret_path`, `matches_secret_name`, `mask_env_line`, `mask_field_origins`, `mask_source_entries`, `build_single_source_report`, `build_merge_report`, `log_merge_step`, `log_field_origins`, `log_single_source_load`), eliminating per-call reads of the `RLock`-guarded `_ConfigProxy` singleton on the hot masking path. Call sites that omit the new optional `masking=` parameter fall back to the process-wide config, preserving full backwards compatibility.
  - Collapsed the dual `masking_mode: MaskingMode` + `masking: MaskingConfig | None` parameter pair, threaded through roughly twenty internal function signatures, into a single required `masking: MaskingConfig` whose `.masking_mode` field carries the effective, already-resolved mode. `MaskingConfig.masking_mode` is no longer `MaskingMode | None = None` but `MaskingMode = "all"` — same default behavior, but the field is no longer optional and downstream code no longer needs to resolve a `None` sentinel. The public API is unchanged: `dature.load(masking_mode=...)`, `Dature.load`, `Loader.__init__`, `Loader.as_decorator`, and the `--masking-mode` CLI flag keep their `MaskingMode | None = None` per-call override, resolved once in `Loader.__init__` via the new `apply_masking_mode()` (replacing `resolve_masking_mode()`). Making `masking` required everywhere below that resolution point turns a forgotten argument into a type error instead of a silent fallback to the process-global config. Breaking change for direct users of `MaskingConfig`: `MaskingConfig(masking_mode=None)` is no longer valid — pass `"all"`, `"secrets_only"`, or `"none"` explicitly (omit the field entirely to get the `"all"` default).
  - `build_secret_paths()` (`dature.masking.detection`) now requires `base_patterns` — the previous fallback to the process-global config was unreachable from every production call site (`Loader` and the merge path always pass it explicitly), and reading the global there meant a forgotten argument would silently fall back to the wrong config instead of erroring. This is an internal helper, not part of the public API.
  - `dature.load()`'s public signature no longer exposes `config` — it was an internal seam used only by `Dature.load()` to thread its instance config through, undocumented, yet rendered verbatim on the API reference page. The implementation moved to a `dispatch()` helper (still module-level, imported by `instance.py`) that keeps accepting `config`; `default_config()`'s bootstrap now builds a `Loader` directly instead of going through the public `load()`.
  - Removed all `global` statements from `config.py`: `_bootstrapping` is replaced by reading `default_config.cache_info().currsize` in the new `resolve_error_display()` helper, and `_legacy_override`/`_legacy_type_loaders` are consolidated into a single `_LegacyState` dataclass whose attributes are mutated in place. `resolve_error_display()` falls back to `BOOTSTRAP_CONFIG.error_display` while `default_config()` has not yet produced a value, instead of calling `default_config()` itself — this keeps a broken `DATURE_*` environment variable surfacing as a `DatureConfigError`, not a `RecursionError`, and as a side effect error rendering after a failed bootstrap load now safely returns built-in defaults instead of re-triggering the bootstrap.
  - `Dature.load()` and `Dature.loader()` no longer duplicate the instance/load-level `type_loaders` merge logic — both now call a shared `_merge_type_loaders()` helper. `Dature.__repr__()` diffs config groups against `_CONFIG_GROUP_NAMES` (derived from `dataclasses.fields(DatureConfig)`) instead of seven hardcoded `if` branches, so it can't drift out of sync with `DatureConfig`. `Dature.load()` calls `dature.main.dispatch()`, imported at module level — it never had a circular-import dependency on `dature.instance`.
- Replace literal `if/elif`-style dispatch on `Literal`-typed values (compare ops, decode modes, `kv_version`, `NestedResolveStrategy`, `ExpandEnvVarsMode`, masking mode, adaptix `NameStyle`, CLI output format, `split_escaped` separator) with exhaustive `match`/`case`, each ending in a terminal `case _ as unknown: raise ValueError(...)` arm instead of silently falling through; calling `load_raw()`/`_fetch()` directly on a bare `Source` now requires `expand_env_vars` to already be resolved to a concrete mode (not `None`) — go through `load()`/`Loader` to get the `config.loading.expand_env_vars` default, or pass it explicitly.

### Removals

- Remove the deprecated `mask_secrets` flag (promised for removal in 1.3) from `load()`, `Loader`,
  the `@load(...)` decorator, `configure(masking={...})`, and the `--mask-secrets` CLI flag. Use
  `masking_mode` (`"all"` / `"secrets_only"` / `"none"`) instead — `mask_secrets=True` maps to
  `masking_mode="secrets_only"`, `mask_secrets=False` maps to `masking_mode="none"`.


## 1.2.0

### Features

- Added :class:`AwsSecretsManagerSource` — loads configuration from a single named AWS
  Secrets Manager secret holding a JSON document. Install via ``pip install dature[aws]``;
  connection settings can be set globally with ``configure(secrets_manager={...})`` or
  ``DATURE_SECRETS_MANAGER__*`` environment variables. Like :class:`VaultSource`, the
  secret's JSON payload is read natively as the config root — no path nesting or key
  splitting. Supports both ``SecretString`` and ``SecretBinary`` payloads, plus
  ``version_id``/``version_stage`` selection. ([#add_secrets_manager_source](https://github.com/reagento/dature/issues/add_secrets_manager_source))
- Added :class:`AwsSsmSource` — loads configuration from AWS Systems Manager Parameter Store's
  hierarchical KV tree. Install via ``pip install dature[aws]``; connection settings can be set
  globally with ``configure(ssm={...})`` or ``DATURE_SSM__*`` environment variables.
  Supports recursive prefix reads with automatic ``/``-based nesting, single-key JSON
  documents as config roots, ``SecureString`` decryption, and ``StringList`` splitting.
  With ``decode="utf-8"`` (the default), JSON-literal collection values (``[1,2,3]``,
  ``{"k":"v"}``) are parsed automatically, giving full type-coercion coverage matching the
  other flat-key sources (ENV, Docker Secrets, ConsulSource, EtcdSource). ([#add_ssm_source](https://github.com/reagento/dature/issues/add_ssm_source))
- Added a load-level ``masking_mode`` parameter (``load()``, ``Loader``, the ``--masking-mode`` CLI
  flag, ``MergeConfig``) mirroring ``MaskingConfig.masking_mode``, so masking aggressiveness can be
  overridden per call, not just globally via ``configure()``.

  Deprecated ``mask_secrets`` (``load()``/``Loader``/``configure(masking={...})``/
  ``DATURE_MASKING__MASK_SECRETS``/``--mask-secrets``) in favor of ``masking_mode``: ``True`` maps to
  ``masking_mode="secrets_only"``, ``False`` maps to ``masking_mode="none"``. Using ``mask_secrets`` emits
  a ``DeprecationWarning`` and will be removed in dature 1.3. If both ``mask_secrets`` and
  ``masking_mode`` are set at the same time, ``masking_mode`` wins — this is not an error. ([#deprecate_mask_secrets](https://github.com/reagento/dature/issues/deprecate_mask_secrets))
- Added a masking ``masking_mode`` (``"all"`` / ``"secrets_only"`` / ``"none"``) to ``MaskingConfig``, controlling
  how aggressively values are redacted in logs, error messages, and ``LoadReport``. The new default
  is ``masking_mode="all"``: every string value is masked, regardless of field name or type. Set
  ``configure(masking={"masking_mode": "secrets_only"})`` to restore the previous behavior of masking only fields
  matched by ``secret_field_names`` or ``SecretStr``/``PaymentCardNumber`` types (plus the random-string
  heuristic). ``masking_mode="none"`` still disables masking entirely.

  Also extended the default ``secret_field_names`` patterns to catch kebab-case field names
  (``secret-key``, ``api-token``, ...) and added bare ``key``, ``uri``, and ``url`` as default patterns.

  The result of a completed load (the final merged data for multi-source loads, or the loaded data
  for single-source loads) is now logged at ``INFO`` instead of ``DEBUG``, so it is visible without
  enabling debug logging. Per-source raw data, merge steps, and field origins remain at ``DEBUG``. ([#mask_all_default](https://github.com/reagento/dature/issues/mask_all_default))
- Added ``--format table`` for ``dature inspect`` to render load reports as boxed ASCII tables.

### Bugfixes

- Fixed error messages leaking the raw offending value even when masking was active: coercion
  failures (e.g. ``int("not_a_number")``, invalid ``timedelta``/``ByteSize``/card-number formats)
  bake the literal input into the exception text (``invalid literal for int() with base 10:
  'secret'``), and this text was returned verbatim regardless of ``masking_mode`` — only the
  displayed source line was masked, not the message itself. The raw value is now redacted from the
  message too whenever the field is considered secret (``masking_mode="all"``, an explicit secret
  path, or the random-string heuristic under ``"secrets_only"``). ([#mask_error_message_leak](https://github.com/reagento/dature/issues/mask_error_message_leak))
- Fixed secret fields not being masked at all when a source's ``name_style`` or ``field_mapping``
  made its raw key spelling differ from the dataclass field name — e.g. ``secret_key`` in the
  schema vs. ``secret-key`` under ``name_style="lower_kebab"``. ``secret_paths`` is built from
  Python field names, but masking previously compared it against raw source keys with exact string
  equality, so any non-trivial ``name_style`` (camelCase, kebab-case, UPPER variants) or explicit
  alias silently skipped masking for that field under ``masking_mode="secrets_only"`` — output keys
  are never renamed by this fix, only the "is this path secret" check is now case/separator
  insensitive. Explicit ``field_mapping`` aliases for already-secret fields (by type or by name) are
  now folded into ``secret_paths`` too, which is required for ``SecretStr``/``PaymentCardNumber``
  fields aliased to an arbitrary name (e.g. ``DATABASE_HOSTNAME``) that canonicalization alone can't
  recognize. Additionally, under ``masking_mode="secrets_only"``, raw keys outside the schema (e.g.
  inside a ``dict[str, str]`` field) are now matched directly against ``secret_field_names``
  patterns. Note: load-level ``secret_field_names=`` extras still only affect schema fields; to
  cover non-schema raw keys as well, set patterns globally via
  ``dature.configure(masking={"secret_field_names": (...)})``. ([#mask_name_style_secret_paths](https://github.com/reagento/dature/issues/mask_name_style_secret_paths))
- Fixed ``mask_json_value`` failing to mask values nested under a matched secret path: only the
  top-level key was checked against ``secret_paths``, so a ``dict`` or ``list`` value under a secret
  field (e.g. a nested dataclass named ``auth`` matched by the ``auth`` pattern) recursed with the
  same ``secret_paths``, and none of its own keys matched — leaking every value inside it in logs,
  error messages, and ``LoadReport``. Matching a secret path now forces masking of every string leaf
  in that subtree, regardless of nested key names, while preserving the original ``dict``/``list``
  structure. ([#mask_nested_leak](https://github.com/reagento/dature/issues/mask_nested_leak))
- Fixed error location lines for structured values (JSON objects, YAML mappings, JSON5) being
  replaced entirely with ``<REDACTED>``, discarding all key names. Keys are now preserved in the
  displayed line and only the individual scalar values are masked: e.g.
  ``{"host": "localhost", "port": 8080}`` becomes
  ``{"host": "<REDACTED>", "port": <REDACTED>}`` instead of the previous
  ``{"host": <REDACTED>``. The caret underline now points at the specific offending field's
  value rather than the entire remainder of the line. Multi-line blocks (YAML block mappings,
  TOML arrays) now show exactly one caret row on the line that contains the broken field's value,
  instead of one row per visible line. Bare/unquoted keys (JSON5 / YAML-in-braces) are also
  correctly masked. Values inside arrays (``["web", "web"]``) are masked again too — a
  regression introduced alongside the key-preservation fix above had left list elements
  untouched. ([#mask_structured_display](https://github.com/reagento/dature/issues/mask_structured_display))

### Refactoring

- Removed the global ``sys.excepthook`` patch installed on ``import dature``. Instead,
  ``DatureError`` and ``DatureErrorGroup`` hide dature's own internal frames from their
  ``__traceback__`` directly, so unhandled dature errors now print a traceback that
  stops at your own call site instead of showing zero frames. This also fixes tracebacks
  in contexts the old hook never reached — ``logging.exception``, ``traceback.print_exc``,
  pytest failures — and no longer eats the traceback of a ``DatureError`` raised by your
  own code outside dature. ([#remove_excepthook](https://github.com/reagento/dature/issues/remove_excepthook))

### Removals

- Removed previously deprecated compatibility shims:

  - ``skip_invalid_fields`` (``load()``/``Loader``/``--skip-invalid-fields``) — use
    ``skip_field_if_invalid`` instead.
  - Passing a ``bool`` to ``skip_field_if_invalid`` — pass ``F.ANY`` (or a field-path filter) instead.
  - ``Source.check_invariants()`` — use ``root_validators`` instead.
  - ``Source.additional_loaders()`` — use ``format_loaders()`` instead.
  - ``VaultSource.url`` / ``VaultConfig.url`` — use ``host``/``port``/``scheme`` instead.

  ([#remove_legacy_deprecation_shims](https://github.com/reagento/dature/issues/remove_legacy_deprecation_shims))


## 1.1.1

### Features

- Added :class:`ConsulSource` — loads configuration from HashiCorp Consul KV store.
  Install via ``pip install dature[consul]``; connection settings can be set globally with
  ``configure(consul={...})`` or ``DATURE_CONSUL__*`` environment variables.
  Supports recursive prefix reads with automatic ``/``-based nesting, single-key JSON
  documents as config roots, and raw ``bytes`` decode mode. With ``decode="utf-8"``
  (the default), JSON-literal collection values (``[1,2,3]``, ``{"k":"v"}``) are parsed
  automatically, giving full type-coercion coverage matching the other flat-key sources
  (ENV, Docker Secrets). ([#add_consul_source](https://github.com/reagento/dature/issues/add_consul_source))
- Added :class:`EtcdSource` — loads configuration from etcd v3's KV store via ``etcd3gw``.
  Install via ``pip install dature[etcd]``; connection settings can be set globally with
  ``configure(etcd={...})`` or ``DATURE_ETCD__*`` environment variables.
  Supports recursive prefix reads with automatic ``/``-based nesting, single-key JSON
  documents as config roots, raw ``bytes`` decode mode, and ``user``/``password`` RBAC
  authentication built on top of ``etcd3gw``'s ``Etcd3Client.post()``. With ``decode="utf-8"``
  (the default), JSON-literal collection values (``[1,2,3]``, ``{"k":"v"}``) are parsed
  automatically, giving full type-coercion coverage matching the other flat-key sources
  (ENV, Docker Secrets, ConsulSource). ([#add_etcd_source](https://github.com/reagento/dature/issues/add_etcd_source))
- :class:`VaultSource` and :class:`VaultConfig` now accept ``host``/``port``/``scheme``
  fields, matching :class:`EtcdSource` and :class:`ConsulSource`. The previous ``url``
  field is deprecated in favor of the three split fields and will be removed in dature 1.2. ([#vault_host_port_scheme](https://github.com/reagento/dature/issues/vault_host_port_scheme))

### Bugfixes

- Fixed error messages for :class:`VaultSource` and :class:`ConsulSource` never showing the
  remote address/path of the failing key. ``format_location()`` built the location's content
  line (address + field/value) and then discarded it whenever the location had no file path or
  env var name — which is always the case for remote sources. ([#fix_remote_source_error_location](https://github.com/reagento/dature/issues/fix_remote_source_error_location))
- Fixed :class:`VaultSource` failing to load ``bytearray`` fields — Vault's native-JSON
  payload has no ``bytearray`` representation, and ``RemoteSource`` previously had no
  loader for it. Also fixed ``float("inf")``/``float("nan")`` silently staying as strings
  instead of coercing to ``float``, since JSON has no native ``Infinity``/``NaN`` literals. ([#remote_source_type_coercion](https://github.com/reagento/dature/issues/remote_source_type_coercion))

### Docs

- Documented the type-coercion matrix for :class:`VaultSource` and :class:`ConsulSource`
  in :doc:`supported_types`, alongside the existing file/env-based sources. ([#remote_supported_types_docs](https://github.com/reagento/dature/issues/remote_supported_types_docs))

### Refactoring

- Migrated :class:`EtcdSource`, :class:`ConsulSource`, and :class:`VaultSource` from the
  removed imperative ``check_invariants()`` hook to declarative validation: single-field
  rules use ``Annotated[..., V ...]`` predicates, ``Literal``-typed fields are checked
  automatically, and cross-field rules use the ``Source.root_validators`` ``ClassVar``
  (renamed from ``source_invariants``). Note this is distinct from ``load()``'s
  ``root_validators=`` parameter, which validates the merged schema instance rather than
  the source itself. ([#declarative_source_root_validators](https://github.com/reagento/dature/issues/declarative_source_root_validators))
- Fix: Change ``VaultSource.mount_point`` type from ``str | None`` to ``str``, using ``""`` as the "unset" sentinel. ``apply_source_config_group`` now treats an empty string the same as ``None`` when falling back to ``VaultConfig.mount_point``, so the global default is no longer silently overridden by an empty value. ([#fix_mypy](https://github.com/reagento/dature/issues/fix_mypy))


## 1.1.0

### Features

- ``field_mapping`` values, ``nested_resolve``, ``field_groups``, and ``secret_field_names`` now accept any ``Sequence`` (e.g. ``list``), not just ``tuple``. ([#widen_sequence_fields](https://github.com/reagento/dature/issues/widen_sequence_fields))

### Docs

- Fixed numerous inaccuracies in ``docs/api-reference.md``: wrong parameter types/defaults (``root_validators``, ``nested_resolve_strategy``), a fabricated ``Loader.invalidate()`` method, a stale Validators section rewritten for the current ``V`` DSL, missing ``ArgparseSource``/``VaultSource`` and ``VaultConfig`` documentation, and missing exception classes (``DatureErrorGroup``, ``ValidatorTypeError``, ``ConfigEnvVarExpandError``, ``CrossRefError``/``CrossRefExpandError``).

  Fixed parameter tables in ``docs/introduction.md`` that no longer matched the ``Source``/``FileSource`` dataclass fields.

  Fixed several ``--8<--`` example includes that rendered empty due to broken indentation or missing ``[start:example]``/``[end:example]`` markers, in ``docs/basic/naming.md``, ``docs/basic/masking.md``, ``docs/advanced/custom_sources.md``, ``docs/advanced/nested-resolve.md``, and ``docs/basic/validation.md``.

### Refactoring

- ``SourceProtocol.format_name``/``location_label``/``config_group`` are now declared as read-only properties instead of ``ClassVar``s. This matches how sources actually expose them (instance-readable, per-class overridable) and requires no changes for existing sources — plain class attributes and ``ClassVar``-annotated fields still satisfy the protocol. ([#protocol_identity_properties](https://github.com/reagento/dature/issues/protocol_identity_properties))

### Removals

- Renamed the custom-source extension point ``Source.additional_loaders()`` to ``Source.format_loaders()`` to make its purpose (per-format adaptix loaders) explicit. Custom sources overriding ``additional_loaders()`` still work but emit a ``DeprecationWarning``; rename the method to ``format_loaders()`` before dature 1.2, when the old name stops being called. ([#rename_additional_loaders](https://github.com/reagento/dature/issues/rename_additional_loaders))
- Renamed the load-level ``skip_invalid_fields`` parameter (``load()``, ``Loader``, and the ``--skip-invalid-fields`` CLI flag) to ``skip_field_if_invalid``, matching the source-level field name of the same behavior. The old name still works as a deprecated alias (``DeprecationWarning``) until dature 1.2; update calls to use the new name before then. ([#rename_skip_invalid_fields](https://github.com/reagento/dature/issues/rename_skip_invalid_fields))
- ``skip_field_if_invalid`` (source-level field and load-level parameter) no longer accepts ``bool`` as its primary form. Use ``F.ANY`` instead of ``True`` to skip any invalid field, an empty sequence (or ``None``) instead of ``False`` to skip nothing, or a sequence of ``F[Config].field`` references for specific fields. Passing a ``bool`` still works but emits a ``DeprecationWarning`` until dature 1.2. ([#skip_field_if_invalid_any_sentinel](https://github.com/reagento/dature/issues/skip_field_if_invalid_any_sentinel))

### Misc

- [#pyright_type_checking](https://github.com/reagento/dature/issues/pyright_type_checking)


## 1.0.0

### Features

- Added ``cache_engine: bool | None`` — a new load-time option (``dature.load(...)``, ``Loader``,
  and ``configure(loading={...})``) that controls whether the compiled engine dature builds
  internally to convert raw source data into your dataclass is retained across loads, independent
  of ``cache`` (which caches the *loaded result*).

  - ``cache_engine=False`` (the default) — nothing about the compiled engine survives a load; it is
    built fresh every time and discarded. A decorated class now retains only a fraction of the
    memory it used to (~30 KiB vs ~100 KiB for a flat 8-field schema).
  - ``cache_engine=True`` — the compiled engine is kept alive for the ``Loader``/class lifetime, so
    repeated loads skip recompiling it. This is the opt-in for a fast, uncached hot path
    (``cache=False`` with frequent reloads).

  The default pairs ``cache=True`` (caches forever) with ``cache_engine=False``, since a cached
  result never needs to recompile the engine again anyway. See the
  `caching docs <https://dature.readthedocs.io/en/latest/advanced/caching/#cache_engine-retaining-the-compiled-engine>`_
  and the updated `benchmarks <https://dature.readthedocs.io/en/latest/comparison/benchmarks/>`_ for
  the concrete speed/memory trade-off.

  ([#cache_engine](https://github.com/reagento/dature/issues/cache_engine))

### Bugfixes

- Invalid ``source.validators`` entries — such as ``V.root(...)`` placed in
  ``source.validators`` instead of ``root_validators=`` — now raise ``TypeError``
  eagerly at ``Loader`` / ``load()`` construction time, regardless of
  ``cache_engine``. Previously, with ``cache_engine=False`` (the default), the
  check was deferred to the first ``load()`` call and the error was wrapped in
  ``DatureConfigError``. ([#eager_source_validators](https://github.com/reagento/dature/issues/eager_source_validators))

### Misc

- [#release_1_0](https://github.com/reagento/dature/issues/release_1_0)


## 0.22.4

### Docs

- Added ``docs/comparison/benchmarks.md`` with performance benchmarks comparing dature against
  pydantic-settings, python-decouple, dynaconf, and hydra across seven scenarios: ENV loading,
  JSON/TOML/YAML/.env file loading, multi-source merge, and caching. Added standalone
  ``benchmarks/`` scripts (``timeit``-based, no pytest) and a ``benchmarks`` dependency group in
  ``pyproject.toml``.

  Build+load memory is reported as retained RSS per build (measured in a fresh subprocess), which
  counts native-extension allocations — pydantic-settings does most of its work in a Rust core that
  ``tracemalloc`` cannot see, so an RSS number is a fair cross-library comparison. ``tracemalloc`` is
  used only for the warm-reuse table, where nothing new stays resident and it is the correct tool. ([#benchmarks](https://github.com/reagento/dature/issues/benchmarks))

### Refactoring

- Several performance improvements to build and load, all behaviour-preserving — a valid config
  loads faster and lighter, a broken one still surfaces the full aggregated, field-located error.

  **Cold build+load (function mode).**

  - The happy path now compiles through a trail-free ``DebugTrail.DISABLE`` retort and replays
    through the rich ``DebugTrail.ALL`` retort only when the load fails. adaptix's default
    ``DebugTrail.ALL`` wraps every field in error-tracking codegen — what gives dature its
    field-path errors, but also the bulk of the loader-compilation cost — so a valid config now
    compiles ~25% cheaper and retains less memory. The split is encapsulated behind a
    ``_DualRetort`` facade; call sites and error extraction are unchanged.
  - Two module-level FAST retorts are precomputed once at import — one for the string-value recipe
    (``EnvSource``/``EnvFileSource``/CLI/``IniSource``), one for the empty recipe
    (``JsonSource``/``TomlSource``/``YamlSource``/etc.) — and reused for any source with no
    customization, avoiding a per-call ``Retort.extend()``. Detection is by recipe content, not
    class, so user-defined sources benefit automatically; a source with any other recipe falls
    through to the existing ``extend()`` path.

  **Warm reuse / hot path (function and decorator mode).**

  - Per-schema static reflection (``enum.Flag`` fields, ``Annotated`` default-fallback validators)
    is precomputed once per ``Loader`` instead of calling ``get_type_hints`` on every ``load()``.
  - The decorator's re-validation loader is built lazily — only when an explicit
    ``Config(field=...)`` override is passed — and ``Config()`` calls without overrides skip the
    redundant ``merge_fields`` + revalidation pass, since data exiting the load pipeline is already
    validated.
  - ``_prepare_for_load()`` is cached and rebuilt only when the active source set changes; the base
    ``Retort`` and the default type-loader providers are module-level singletons; and the ``when=``
    enabled-set computation is skipped entirely when no source uses ``when=``.

  **EnvSource.** Values for env vars outside ``prefix`` (or, when set, outside the ``Absolute``
  alias set) are no longer decoded from bytes. A new ``_iter_raw_items`` hook on ``FlatKeySource``
  filters by key first and only decodes accepted values, so cost scales with the number of matched
  variables instead of the whole environment.

  ([#performance](https://github.com/reagento/dature/issues/performance))


## 0.22.3

### Features

- ``DockerSecretsSource`` now accepts per-source ``encoding``, ``skip_if_missing``,
  and ``skip_if_broken`` fields, overriding the loader-level defaults for that
  specific source. ([#docker-secrets-per-source-opts](https://github.com/reagento/dature/issues/docker-secrets-per-source-opts))

### Removals

- Removed ``encoding_for_errors()`` from ``FileSourceProtocol``; use the
  ``encoding`` attribute directly instead.  Moved ``build_line_index()`` from
  ``SourceProtocol`` to ``FileSourceProtocol`` — custom sources that are not
  file-based no longer need to implement it. ([#protocol-encoding-cleanup](https://github.com/reagento/dature/issues/protocol-encoding-cleanup))


## 0.22.2

### Refactoring

- Decorator mode now creates a true subclass of the target dataclass instead of
  patching ``__init__`` and ``__post_init__`` in-place. The original class is
  completely untouched after decoration; ``isinstance(Config(), OriginalConfig)``
  continues to work. Root-validator errors now include source-file location info
  (same as field-level errors). Internal: root validators are folded back into
  the final adaptix retort (``final_retort``) via ``ConstructorOverrideProvider``,
  eliminating the separate ``coerce_and_construct`` step; ``RetortCache`` gained a
  public ``prewarm()`` method; the defunct ``root_retort()`` variant was removed. ([#decorator-subclass](https://github.com/reagento/dature/issues/decorator-subclass))
- Introduce ``SourceProtocol`` runtime-checkable Protocol. All internal type hints updated to reference ``SourceProtocol``; ``Source`` is now used solely as a base class for inheritance. File-specific fields (``skip_if_broken``, ``skip_if_missing``) removed from ``Source`` and moved to ``FileFieldMixin``. Location-reporting methods (``resolve_location``, ``build_line_index``, ``compute_line_carets``) moved into ``SourceProtocol``; ``file_content`` removed from ``resolve_location`` — each source reads its own file content internally. ``__dataclass_fields__`` added to ``SourceProtocol``, making the dataclass requirement explicit and removing all ``is_dataclass()`` guards from the loading machinery. Add ``FileSourceProtocol`` — a ``@runtime_checkable`` Protocol exposing ``skip_if_broken``, ``skip_if_missing``, ``file_path_for_errors()``, and ``encoding_for_errors()``; all ``isinstance(source, FileFieldMixin)`` checks in the loading/error machinery replaced with ``isinstance(source, FileSourceProtocol)``. Split ``docs/advanced/custom_types.md`` into ``custom_types.md`` (type loaders) and ``custom_sources.md`` (custom source classes + protocol-based sources guide). ([#source](https://github.com/reagento/dature/issues/source))


## 0.22.1

### Refactoring

- Extract `_finalize_load` from `loading.merge` to deduplicate the identical coerce → per-source field-pass → root construction → default fallback tail shared by `load_single` and `load_and_merge`; the intentional single/multi error-reporting asymmetry (single defers field-pass errors into one ExceptionGroup, multi raises per-source immediately) is preserved via an `error_mode` parameter; move Flag-field coercion to the per-source step so it consistently precedes field-level validation in both paths; rewrite the loading and merging architecture diagrams in the docs to be accurate, complete, and visually consistent. ([#unify_load_tail](https://github.com/reagento/dature/issues/unify_load_tail))


## 0.22.0

### Features

- Added `Absolute` — a `str` subclass for `field_mapping` aliases that bypasses the source `prefix`. Wrap any alias with `Absolute("RAW_KEY")` to match it against the original key regardless of prefix, across all source types (ENV, Docker secrets, file-based). ([#absolute_alias](https://github.com/reagento/dature/issues/absolute_alias))
- Field validators (`Annotated` predicates and `source.validators`) now fire per-source, only for fields that the source actually provided, on the coerced value. Fields that a source did not provide are not validated by that source's pass. Fields that come solely from defaults are validated once at the end on the final object.

  This means an invalid intermediate value raises even if a later source would have overwritten it, and a default value is never falsely validated against a source that did not supply it. ([#per_source_field_validation](https://github.com/reagento/dature/issues/per_source_field_validation))
- Field validators (`Annotated` predicates and `source.validators`) now fire per-source, only for fields that the source actually provided, on the coerced value. Fields that a source did not provide are not validated by that source's pass. Fields that come solely from defaults are validated once at the end on the final object.

  Root validators have been promoted to a schema-level concern: pass them via `root_validators=` on `load()` / `Loader` / `configure()` — see the `schema_root_validators` and `source_root_validators` changelog entries.

  Internal: validating retort is no longer built when a source has no validators (`Annotated` predicates or `source.validators` absent); single-source and multi-source loading each run one field-validation pass per source followed by a single root-retort pass at the end. ([#per_source_validators](https://github.com/reagento/dature/issues/per_source_validators))
- Root validators are now schema-level: pass them via `root_validators=` on `load()`, `Loader`, and `configure()` instead of on the source. They run once on the final merged dataclass instance.

  ```python
  # before
  load(JsonSource(file=..., root_validators=(V.root(check),)), schema=Config)

  # after
  load(JsonSource(file=...), schema=Config, root_validators=(V.root(check),))
  ``` ([#schema_root_validators](https://github.com/reagento/dature/issues/schema_root_validators))
- New `skip_if_missing` parameter on `load()`, `Loader`, and `Source` — silently skips a source whose file does not exist, independently of `skip_if_broken` (parse errors).

  ```python
  # global flag
  load(JsonSource(file="local.json"), EnvSource(), schema=Config, skip_if_missing=True)

  # per-source override
  load(
      JsonSource(file="required.json"),
      JsonSource(file="optional.json", skip_if_missing=True),  # only this source is optional
      schema=Config,
  )
  ``` ([#skip_if_missing](https://github.com/reagento/dature/issues/skip_if_missing))

### Bugfixes

- Fixed exception chaining when `skip_field_if_invalid` exhausts all sources for a required field: the intermediate error was incorrectly set as `__cause__`, causing Python to print a noisy double-group traceback instead of the clean `Config loading errors` format. ([#skip_invalid_error_chain](https://github.com/reagento/dature/issues/skip_invalid_error_chain))

### Docs

- Restructured the documentation:

  - Added `basic/field-paths.md` — single reference page for `F` field path syntax (three forms, usage table, `F` vs `ref` distinction).
  - Added section index pages (`basic/index.md`, `advanced/index.md`) with reading-order tables.
  - Moved `cli_source` and `remote_source` from Basic to Advanced; split each into a concrete-source page and a custom-base-class page (`advanced/cli/argparse.md`, `advanced/cli/custom.md`, `advanced/remote/vault.md`, `advanced/remote/custom.md`). Added CLI / Remote subgroups to the Advanced nav.
  - Merged `source-strategy.md` into `field-strategies.md` and renamed it `merge-strategies.md` (covers both per-field and per-source strategies in one place).
  - Removed the stale `validators.md`; moved the V-DSL predicate table into `basic/validation.md`.
  - Reorganised Advanced nav into four subgroups: Merging & Strategies, Sources, Values, Observability.

  ([#docs_restructure](https://github.com/reagento/dature/issues/docs_restructure))
- • Deleted / moved long text out of example scripts into the docs pages.
  • Kept the docs code samples focused on the real example, with less noise.
  • Updated the docs pages to include the right code blocks from each file.
  • Cleaned up comments, docstrings, and extra setup that was not needed in the rendered examples.
  • Kept the examples runnable and changed the behavior as little as possible. ([#127](https://github.com/reagento/dature/issues/127))

### Refactoring

- Restored `AliasProvider` as a `Provider` subclass; `build_alias_loaders` and the `schema` parameter to `build_base_recipe`/`get_name_mapping_providers` removed. Internal adaptix dependencies are imported from `dature._adaptix_compat`. ([#alias_provider_class](https://github.com/reagento/dature/issues/alias_provider_class))
- Internal: `RetortCache` now computes root-validator providers once at construction time (instead of per-source on every `root_retort()` call), which also validates the `root_validators` argument shape early. The now-redundant standalone `create_root_validator_providers` call and `self._root_validators` attribute on `Loader` have been removed. Dead `root_validators` field on `MergeConfig` removed. ([#loader_init_import](https://github.com/reagento/dature/issues/loader_init_import))
- Removed mutable `_loaded_cache` state from `RemoteSource`. Raw fetch results are now
  forwarded explicitly via `LoadRawResult.loaded_data` and carried in the per-source
  rendering context (alongside `file_content`) rather than stored on the source DTO itself.
  This makes `Source` a pure config DTO with no runtime state.

  Deleted the unused `create_retort`, `create_probe_retort`, and `create_validating_retort`
  factory functions — all retort construction now goes through `RetortCache` which builds
  variants via `Retort.extend()`. ([#remote_loaded_cache](https://github.com/reagento/dature/issues/remote_loaded_cache))
- Moved `resolve_nested_owner` from `expansion.alias_provider` to `field_path`, where it lives alongside `resolve_field_type` (now its thin wrapper). Updated all internal imports accordingly. ([#resolve_nested_owner](https://github.com/reagento/dature/issues/resolve_nested_owner))
- Move retort cache off `Source` into `Loader` via a new `RetortCache` class; `source.retorts` removed. Fix `clone_source` leaking `_loaded_cache` from remote sources. Now keys retorts by stable positional source index instead, so no source-level bookkeeping is needed to survive cloning. ([#retort_cache](https://github.com/reagento/dature/issues/retort_cache))
- Move single-source loading (`load_single`) and the decorator re-validation builder (`build_revalidation`) into `dature.loading.merge` alongside `load_and_merge`, so `Loader` delegates to public helpers only; deduplicate the root/field error-merge into a shared helper; rename internal variables to be clear and unprefixed. ([#separate_load_context_concerns](https://github.com/reagento/dature/issues/separate_load_context_concerns))
- Split `dature.loading.merge` into focused modules; consolidate seven scattered nested-dict path helpers into `dature.nested_dict`; move `validate_all_field_groups` to `dature.merging.field_group` and `get_validator_providers` to `dature.validators.base`; rename internal package `loaders` → `coercion` to resolve the naming clash with the public `Loader` class; fold `field_validation` + `revalidation` into `loading.field_pass` to make the two validation layers distinct by name (`validators/` = define checks, `loading/field_pass.py` = run checks at load time); remove adaptix `Provider`/`loader` re-exports from `dature.coercion`; de-abbreviate all local variable names throughout the loading pipeline. ([#split_loading_modules](https://github.com/reagento/dature/issues/split_loading_modules))

### Removals

- `dature.get_load_report` is renamed to `dature.load_report`.
  The underlying module is also renamed from `dature.load_report` to `dature.report`:

  ```python
  # before
  from dature import get_load_report
  from dature.load_report import LoadReport

  # after
  from dature import load_report
  from dature.report import LoadReport
  ``` ([#report_rename](https://github.com/reagento/dature/issues/report_rename))
- `skip_broken_sources` parameter of `load()` and `Loader` is renamed to `skip_if_broken` and now covers **only parse/config errors** (invalid syntax, malformed files). It no longer silently skips missing files.

  ```python
  # before
  load(..., skip_broken_sources=True)

  # after
  load(..., skip_if_broken=True)  # parse errors only
  load(..., skip_if_missing=True)  # missing files only
  load(..., skip_if_broken=True, skip_if_missing=True)  # both
  ``` ([#skip_broken_rename](https://github.com/reagento/dature/issues/skip_broken_rename))
- `Source.root_validators` has been removed. Use the new `root_validators=` parameter on `load()` / `Loader` / `configure()` instead. See `schema_root_validators` change for migration details. ([#source_root_validators](https://github.com/reagento/dature/issues/source_root_validators))
- `Source`, `CliSource`, `FileSource`, and `RemoteSource` are no longer exported from the top-level `dature` namespace.
  Import them from `dature.sources.base` instead:

  ```python
  from dature.sources.base import Source, CliSource, FileSource, RemoteSource
  ``` ([#sources_base](https://github.com/reagento/dature/issues/sources_base))


## 0.21.0

### Features

- Added `When` DSL for expressive conditional source conditions.

  `When("${VAR}") == "value"`, `.in_(...)`, `.not_in(...)`, and the `&`, `|`, `~` combinators enable OR, NOT, and nested logic that the old dict-based `when=` could not express.

  ```python
  from dature import When

  # OR across different templates
  when=(When("${APP_ENV}") == "prod") | (When("${REGION}") == "eu")

  # NOT
  when=~(When("${APP_ENV}") == "prod")

  # AND (explicit)
  when=(When("${APP_ENV}") == "prod") & When("${REGION}").in_("eu", "us")
  ``` ([#when_dsl](https://github.com/reagento/dature/issues/when_dsl))

### Bugfixes

- fix retort cache collision when two sources of the same type have different
  per-source config (name_style, field_mapping, validators, root_validators).
  Validating and probe retorts are now stored in source.retorts per-instance using
  sentinel keys instead of a Loader-level shared dict keyed by source type — clones
  produced by prepare_sources share the retorts dict via copy.copy shallow copy so
  pre-warmed retorts survive cloning without any extra work.

  PatchContext.validation_loader / error_ctx declared non-optional in protocol
  but initialised to None — calling Cls() in decorator mode before first .load()
  raised TypeError. Protocol updated to reflect real nullability; new_post_init now
  guards on None and runs original __post_init__ without validation in that case. ([#arch-audit-bugfix](https://github.com/reagento/dature/issues/arch-audit-bugfix))
- Concurrent calls to ``configure()`` could silently lose each other's updates
  due to an unguarded read-modify-write. ``_ConfigProxy`` now uses a
  ``threading.RLock`` around ``ensure_loaded``, ``set_instance``, and the full
  body of ``configure()`` so the read + merge + write is atomic. ([#arch-audit-config-thread-safety](https://github.com/reagento/dature/issues/arch-audit-config-thread-safety))
- Missing optional dependency now raises a human-readable ImportError that names
  the missing package and the install command (e.g. ``pip install 'dature[yaml]'``).
  Previously the bare ``ModuleNotFoundError: No module named 'ruamel.yaml'`` gave no
  hint about which dature extra to install. Affects yaml, toml, json5, and vault
  sources. ([#arch-audit-optional-dep-errors](https://github.com/reagento/dature/issues/arch-audit-optional-dep-errors))

### Docs

- Add runtime load() tests for diamond cross-source dependency graphs (H3) and
  two tests for the mypy plugin (H6): one that verifies ``Config()`` is accepted
  without arguments when the plugin is active, and one that confirms mypy reports
  ``call-arg`` errors when the plugin is absent.

  Add a comment to ``load()`` documenting that in decorator mode the cache is
  keyed on the enabled-source set, not on source content — stale data may be
  returned if an env var changes value within the same TTL window. ([#arch-audit-tests](https://github.com/reagento/dature/issues/arch-audit-tests))
- Restructured `conditional_sources` doc: merged "Allowing multiple values", "Combining conditions (AND)", and "OR conditions" into a single tabbed `## Combining conditions` section, one tab per operator (`in_()`, `not_in()`, `&`, `|`, `~`). Fixed stale dict-era wording and broken syntax-reference table links. ([#conditional_sources_doc_tabs](https://github.com/reagento/dature/issues/conditional_sources_doc_tabs))
- Documentation examples have been moved from `examples/docs/` to `docs/examples/` to align with MkDocs conventions and simplify the build configuration. ([#docs_examples_move](https://github.com/reagento/dature/issues/docs_examples_move))

### Refactoring

- Reimplement field-alias expansion on adaptix's public `loader()` + `Chain.FIRST`
  API instead of a custom internal `Provider`, removing all `adaptix._internal`
  imports from `expansion/alias_provider.py`. ([#alias-provider-public-api](https://github.com/reagento/dature/issues/alias-provider-public-api))
- Remove unused topo_order field from CrossRefPlan; keep cycle detection via _topological_sort. ([#arch-audit-dead-code](https://github.com/reagento/dature/issues/arch-audit-dead-code))
- CLI/argparse error locations now show the argument value alongside the flag
  (``--host localhost`` instead of just ``--host``) and place the caret under
  the value, matching the detail level of env and docker-secrets locations.

  Extracted the duplicated "value → line_content + line_carets" arithmetic from
  EnvSource and DockerSecretsSource into a shared ``FlatKeySource._value_line_carets``
  static method, eliminating the two copies of the same multi-line caret loop. ([#arch-audit-error-rendering](https://github.com/reagento/dature/issues/arch-audit-error-rendering))
- Performance improvements and internal API cleanup (no behaviour change):

  - ``make_retort_key(source, type_loaders)`` replaces two private functions
    (``_make_retort_key`` in ``loader`` and ``_retort_cache_key`` in ``retort``).
    ``source.retorts`` is now keyed by source *type* instead of schema type —
    one retort instance per (source-type, type-loaders) pair instead of one per
    (schema, type-loaders).
  - ``create_retort`` / ``create_probe_retort`` accept a pre-built ``base_recipe``
    directly; ``build_base_recipe`` is called once per source in ``Loader.__init__``
    and shared across all three retort builders — was called 2-3× per source.
  - ``Loader.secret_paths`` is forwarded into ``load_and_merge`` so
    ``build_secret_paths`` is not re-run on every multi-source ``.load()``.
  - Pre-warmed ``_probe_retorts`` are threaded through ``load_and_merge → LoadCtx``
    so the merge path reuses the Loader cache instead of creating a new probe
    retort per source per call.
  - ``get_type_hints(load)`` is resolved once via ``@cache`` (``_load_type_hints``)
    instead of three times per CLI run.
  - ``build_secret_paths`` internal cache replaced with ``@lru_cache(maxsize=128)``
    to bound memory when dynamically-created schemas accumulate.

  ([#arch-audit-perf](https://github.com/reagento/dature/issues/arch-audit-perf))
- Fix five stale docstring references to ``multi.py`` in ``merge_runtime.py`` — the module was renamed to ``merge.py`` during a previous loading-layer refactor and these were left behind. ([#arch-dead-multi-refs](https://github.com/reagento/dature/issues/arch-dead-multi-refs))
- Extract ``prepare_loaded_source`` (+ ``PreparedSource``) into
  ``loading/source_loading.py`` as a shared helper for the five identical
  pre-processing steps that ``_do_load_single`` and ``LoadCtx.load`` previously
  duplicated: error_ctx rebuild on nested_conflicts, file_content read, and
  ``apply_skip_invalid`` filtering. Remove the now-dead ``apply_merge_skip_invalid``
  wrapper from ``merge_runtime.py``. ([#arch-dedup-single-multi-load](https://github.com/reagento/dature/issues/arch-dedup-single-multi-load))
- Rename internal modules for clarity: extraction/rendering in errors/, scalars/mask_config in loaders/loading/, validators/aliases,
    type_aliases; formalize Source.check_invariants() hook with Protocol. ([#arch-naming-cleanup](https://github.com/reagento/dature/issues/arch-naming-cleanup))
- Promote `Source._build_line_index` and `Source._compute_line_carets` to public methods.

  Both methods are part of the error-location protocol and were already called
  cross-package from `errors/location.py` with `# noqa: SLF001` suppressions.
  Making them public removes the suppressions and makes the contract explicit for
  authors of custom Source subclasses. ([#arch-public-line-index](https://github.com/reagento/dature/issues/arch-public-line-index))
- Rename internal ``_LoadReport`` to ``_LoadCtxSnapshot`` in ``merge_runtime.py`` to
  distinguish it from the public ``LoadReport`` aggregate. Add ownership docstrings
  to ``report_types.py``, ``load_report.py``, and ``merge_runtime.py`` making the
  three-layer separation explicit. ([#arch-report-types-ownership](https://github.com/reagento/dature/issues/arch-report-types-ownership))
- Move `sources/retort.py` → `loading/retort.py`.

  The retort-building engine (`build_base_recipe`, `create_validating_retort`,
  `transform_to_dataclass`, retort cache keys) had no Source subclass and was
  consumed exclusively by the `loading/` layer. Moving it there makes `sources/`
  a clean leaf package of config-source classes only. ([#arch-retort-move](https://github.com/reagento/dature/issues/arch-retort-move))
- Split ``sources/base.py`` (776 lines) into four focused modules: ``presentation.py``
  (caret/line-range helpers as free functions), ``file_source.py`` (``FileFieldMixin``
  and ``FileSource``), ``flat_key.py`` (``FlatKeySource``), and ``remote.py``
  (``RemoteSource``). Test files mirrored accordingly (``test_file_source.py``,
  ``test_remote.py``). ([#arch-split-base-sources](https://github.com/reagento/dature/issues/arch-split-base-sources))
- Switch `Loader`, `Mediator`, `Provider` to adaptix's public API; funnel remaining
  adaptix internals through a single `_adaptix_compat` shim so an adaptix version
  bump only needs fixing in one place. ([#reduce-adaptix-internal-coupling](https://github.com/reagento/dature/issues/reduce-adaptix-internal-coupling))

### Removals

- The dict-based `when={"${VAR}": "value"}` syntax has been removed.

  Migrate to the `When()` DSL:

  | Old | New |
  |-----|-----|
  | `when={"${ENV}": "prod"}` | `when=When("${ENV}") == "prod"` |
  | `when={"${ENV}": ("dev", "local")}` | `when=When("${ENV}").in_("dev", "local")` |
  | `when={"${A}": "x", "${B}": "y"}` | `when=(When("${A}") == "x") & (When("${B}") == "y")` | ([#when_dict](https://github.com/reagento/dature/issues/when_dict))

### Misc

- [#ci-typing-extensions-compat](https://github.com/reagento/dature/issues/ci-typing-extensions-compat), [#docs_examples_tests](https://github.com/reagento/dature/issues/docs_examples_tests)


## 0.20.0

### Features

- Add cross-source references: ``${@tag.key}`` syntax in source init-fields.
  Sources are loaded in topological order resolved from their inter-dependencies.
  Cycles and tag collisions on referenced tags raise ``DatureConfigError`` with a descriptive message.
  ``$$`` escapes a literal ``$``.

  Cross-ref interpolation is now applied lazily inside the loading pipeline: each source's
  ``load_raw()`` is called exactly once, with ``${@...}`` fields resolved immediately before
  that single call. ``_validate()`` also runs after interpolation, so credential sources like
  ``VaultSource`` see real values in their URL/token fields instead of literal ``${@...}`` strings.

  ``CliSource`` cross-refs now use the same dot-notation as all other sources (``${@cli.db.host}``)
  instead of the flat separator notation (``${@cli.db__host}``).

  When a dependency source is skipped (``skip_if_broken=True`` and the source fails to load),
  its tag contributes an empty dict to the cross-ref context so that ``${@tag.key:-default}``
  fallback expressions on downstream sources still resolve cleanly.

  Exception hierarchy: introduced ``DatureErrorGroup`` as a base ExceptionGroup without ``dataclass_name``;
  ``CrossRefExpandError`` inherits from it directly. ``DatureConfigError`` and all its subclasses
  drop ``__new__`` overrides — construction uses ``__init__`` only. ([#cross_source_refs](https://github.com/reagento/dature/issues/cross_source_refs))
- Add ``when=`` to ``Source``: a declarative condition that enables a source only when all key→value pairs match after template expansion.  Keys support env-var substitution (``${VAR}``, ``${VAR:-default}``) and cross-source references (``${@tag.key}``).  Disabled sources contribute no data to the merge and do not participate in the cross-ref dependency graph — enabling the prod/dev token pattern without ``if``/``else`` around ``load()``. ([#source_when](https://github.com/reagento/dature/issues/source_when))

### Bugfixes

- Unhandled exceptions out of `dature.load()` no longer print a Python traceback header. Non-dature exceptions raised inside dature (`FileNotFoundError`, parser errors, user `__post_init__` failures) are now wrapped at the `Loader.load()` boundary into `DatureConfigError`, so a single `sys.excepthook` (installed on import) renders them via `traceback.print_exception(..., tb=None)`. The same exception classes raised entirely from user code outside dature are unaffected and still print with the normal traceback. ([#clean_stderr_excepthook](https://github.com/reagento/dature/issues/clean_stderr_excepthook))
- Fix field_mapping aliases not matching in sources that normalize key case (EnvSource, EnvFileSource, DockerSecretsSource, IniSource). Aliases such as "DB_PASSWORD" now correctly map to the dataclass field regardless of whether the source lowercases its keys. ([#field_mapping_uppercase](https://github.com/reagento/dature/issues/field_mapping_uppercase))
- ``FieldRef`` is now typed as ``Any`` instead of a fixed union of primitive types.
  Fields in user dataclasses can be of any type (including custom classes), so the previous union was incomplete and caused false mypy errors when using ``F[DataClass].field`` as a ``field_mapping`` key. ([#field_ref_any](https://github.com/reagento/dature/issues/field_ref_any))
- Fix three related `Loader` bugs: decorator footgun (env vars read at import/construction time caused `DatureError` before first `load()`), validation_loader built from init-time last source instead of runtime last source (wrong retort used when lazy `when=` disables the init-chosen source), and `all sources filtered out by when=` raising a bare `DatureError` instead of a `DatureConfigError` group like all other load errors. ([#loader_defer_env](https://github.com/reagento/dature/issues/loader_defer_env))

### Refactoring

- Minor architectural cleanup: ``Loader.load()`` now re-evaluates ``when=`` conditions on every call and auto-clears the cache when the enabled-source set changes; ``DatureConfigError.__init__`` accepts ``BaseException`` items to avoid silent type-ignore; ``Loader._debug`` renamed to public ``Loader.debug``; ``should_skip_broken`` documents that ``when=False`` takes priority over ``skip_if_broken``; ``conditional_sources.md`` gains a section on ``when=``/``skip_if_broken`` precedence. ([#arch_cleanup](https://github.com/reagento/dature/issues/arch_cleanup))
- Unify the single-source and multi-source loading paths through a single `MergeConfig` (removes `prepare_single_source`); split `_do_load_multi` into `_run_merge` + `_validate_merged` for readability; move all env-dependent setup out of `Loader.__init__` into `_prepare_for_load` called on each `.load()`; extract `_make_retort_key` helper and replace `_get_validation_loader` (id-based memoization) with a straightforward `_build_validation_loader`. ([#loader_unify_single_multi](https://github.com/reagento/dature/issues/loader_unify_single_multi))


## 0.19.1

### Bugfixes

- Fix field_mapping aliases not matching in sources that normalize key case (EnvSource, EnvFileSource, DockerSecretsSource, IniSource). Aliases such as "DB_PASSWORD" now correctly map to the dataclass field regardless of whether the source lowercases its keys. ([#field_mapping_uppercase](https://github.com/reagento/dature/issues/field_mapping_uppercase))
- ``FieldRef`` is now typed as ``Any`` instead of a fixed union of primitive types.
  Fields in user dataclasses can be of any type (including custom classes), so the previous union was incomplete and caused false mypy errors when using ``F[DataClass].field`` as a ``field_mapping`` key. ([#field_ref_any](https://github.com/reagento/dature/issues/field_ref_any))


## 0.19.0

### Features

- Add `encoding` field to `FileSource` (and `EnvFileSource`) and a matching `loading.encoding` global default. Default is `None` (Python's `open()` default — platform locale encoding), so existing behavior is unchanged. Set `encoding="utf-8"` on a source or via `configure(loading={"encoding": "utf-8"})` for explicit control.
- Re-export `Provider` and `loader` from `dature.loaders` so custom sources no longer need `from adaptix import ...`.
- ``cache`` parameter on ``dature.load()`` now accepts ``datetime.timedelta`` for TTL-based invalidation (in addition to ``bool``); TTL is bucket-aligned so every class loaded inside the same window invalidates at the exact same instant. Introduced public ``dature.Loader`` class as the explicit carrier of load-time state — including cache. ``dature.load(*sources, schema=Cls, ...)`` is now a thin shortcut for ``Loader(*sources, schema=Cls, ...).load()`` and does not retain cache across calls (throwaway loader). To make caching useful in function mode, construct a ``Loader`` explicitly and reuse the instance. Decorator-mode caching (``@dature.load(...)``) is unchanged. ``LoadingConfig.cache`` accepts the same union type, and ``DATURE_LOADING__CACHE`` can be set to a ``timedelta`` string (e.g. ``0:00:30``) for the same effect.

### Bugfixes

- Fix `read_file_content` in the error formatter to use the source's `encoding` setting. Previously, error location display for `FileSource`/`EnvFileSource` with a non-default encoding (e.g. `cp1251`) would silently fall back to the platform encoding, causing `UnicodeDecodeError` that suppressed line-content from error messages.

### Refactoring

- Internal: comprehensive restructuring of the loading subsystem and import graph. No public API change for end users.

  **Module layout changes:**

  - ``loading/single.py`` removed; per-source report factory moved to ``load_report.py``, logger to ``loader.py``.
  - ``loading/multi.py`` renamed to ``loading/merge.py`` (stripped to merge mechanics only).
  - ``loading/merge_config.py`` deleted.
  - New ``loading/merge_runtime.py`` houses the mutual-annotation triangle (``MergeConfig`` ↔ ``SourceMergeStrategy`` ↔ ``LoadCtx``) together with per-source helpers (``apply_source_init_params``, ``apply_source_config_defaults``, ``resolve_type_loaders``, ``should_skip_broken``, ``resolve_skip_invalid``, ``apply_merge_skip_invalid``).
  - ``loading/source_loading.py`` reduced to ``enrich_skipped_errors``.
  - ``SourceEntry`` / ``FieldOrigin`` extracted to ``report_types.py``; ``LoadReport`` extracted to ``load_report.py`` — breaks the ``report_types ↔ merge_runtime`` cycle.
  - ``SkippedFieldSource`` / ``SourceContext`` moved to ``errors/location.py`` (next to ``ErrorContext``).
  - ``CaretSpan`` / ``LineRange`` / ``SourceLocation`` extracted to ``errors/loc_types.py``, breaking the ``errors.message → errors.exceptions`` dependency.
  - ``FieldValidators`` alias extracted to new ``validators/types.py``; ``types.py`` no longer imports from ``validators``.
  - ``string_value_loaders`` moved from ``sources/retort.py`` to ``sources/base.py``.
  - ``strategies/source.py`` no longer re-exports ``LoadCtx`` / ``SourceMergeStrategy``.

  **Import hygiene:**

  - ``typing.TYPE_CHECKING`` is now banned project-wide (enforced by ruff ``flake8-tidy-imports``); all imports are at module level.
  - All function-scope ``# noqa: PLC0415`` imports removed; remaining circular import cycles broken structurally by the module layout changes above.

  **Potentially breaking for subclasses** (private API): ``_BaseYamlSource._yaml_version()`` now returns ``tuple[int, int]`` instead of ``ruamel.yaml.docinfo.Version``; ``_BaseTomlSource._toml_version()`` annotation changed to ``Literal["1.0.0", "1.1.0"]``.
- Internal: merged `path_finders/` module into the corresponding `sources/` files. No public API change.

  **What changed:**

  - `src/dature/path_finders/` removed entirely (was internal, never exported).
  - `src/dature/_descriptors.py` (`classproperty`) removed — no longer needed.
  - `Source.path_finder_class` class variable removed.
  - New `Source._build_line_index(content: str) -> dict[tuple[str, ...], LineRange] | None` method added.
    Default returns `None` (no diagnostics). Format sources override it to return a line map.
  - Line-lookup logic for yaml, toml, json, json5, ini now lives in the same file as the corresponding `Source` class (e.g. `sources/yaml_.py` contains `_build_yaml_line_map` and `_walk_yaml_mapping`).
  - `_find_parent_line_range` in `Source` updated to accept a dict instead of a `PathFinder` instance.
  - Tests from `tests/path_finders/` moved to `tests/sources/test_<fmt>_line_index.py`.

  **For custom Source subclasses** (private API): if you previously set `path_finder_class` on a custom source, override `_build_line_index` instead. Return a `dict[tuple[str, ...], LineRange]` mapping dotted key paths to line ranges, or `None` to disable diagnostics.


## 0.18.0

### Features

- Add ``dature`` CLI with ``inspect`` (prints the load report) and ``validate`` (exits 0 on success, 1 on validation failure) subcommands. Sources are passed as ``--source type=dature.JsonSource,file=config.json`` (Docker-style key=value, ``\,`` and ``\=`` escape separators in values), and the schema as ``--schema myapp.config:Settings``. Global flags mirror ``load()`` and are generated from its signature.

  Add ``ArgparseSource`` and the abstract ``CliSource`` base — a Source for loading command-line arguments into a dataclass. ``ArgparseSource`` takes a user-built ``argparse.ArgumentParser`` (the parser reads ``sys.argv`` itself; supports any depth of subparsers, mapped to nested fields). Bool flags always feed into the result; non-bool args only when explicitly passed, so CLI safely composes with file/env sources via ``load()``. ``CliSource`` is the extension point for click/typer/custom parsers — implement ``_parse_argv()`` and you're done. ([#84](https://github.com/reagento/dature/issues/84))
- Add ``RemoteSource`` (abstract base for Sources that fetch from remote services) and the first concrete remote: ``VaultSource`` for HashiCorp Vault. Supports KV v1 and KV v2, token and AppRole authentication, optional Vault Enterprise namespace. Connection settings (url, credentials, mount_point, kv_version) can be set per-instance, via ``dature.configure(vault={...})``, or via ``DATURE_VAULT__*`` env vars; instance-level fields take precedence. Install via ``pip install dature[vault]``. Integration tests requiring a running Vault container are gated behind the ``integration`` pytest marker (excluded from the default ``pytest`` run; run via ``pytest -m integration`` with ``testcontainers[vault]`` installed).

### Bugfixes

- Fix ``LoadReport.sources[*].file_path`` and ``LoadReport.field_origins[*].source_file`` to contain a path string rather than the ``repr()`` of a ``pathlib.Path`` (e.g. ``"PosixPath('...')"``).

  Fix ``dature ... --secret-field-names X`` crashing with ``TypeError: unhashable type: 'list'``. The CLI schema declares ``secret_field_names`` as ``list[str]`` (argparse ``action="append"`` produces a list), but ``load()`` expects ``tuple[str, ...]`` and uses it as part of a dict cache key. ``build_load_kwargs_from_dataclass`` now coerces the list back to a tuple at the load() boundary for any param whose ``load()`` annotation is tuple-shaped.

  Fix ``CliSource`` error messages displaying flag names in upper case (e.g. ``--DB--HOST``). The base ``FlatKeySource`` uppercases via ``_build_var_name`` because that matches env-var convention (``APP_DB_HOST``); ``CliSource`` now overrides ``_build_var_name`` to preserve case, so both ``NestedConflict.used_var`` (built during nested-conflict detection) and the flag name rendered in error messages remain in their original case (``--db--host``).

  ``CliSource`` (and therefore ``ArgparseSource``) now defaults ``expand_env_vars`` to ``"disabled"``. The shell has already expanded ``$VAR`` before values reach Python; re-expanding silently turned quoted literals like ``--password '$ecret'`` into empty strings. Users who want CLI values re-expanded can opt in by passing ``expand_env_vars="default"`` (or ``"empty"`` / ``"strict"``) explicitly.

  Fix mixed path separators on Windows when a ``Path`` is passed to a file-based ``Source`` and contains an ``$ENV_VAR`` whose value uses ``/``. ``Toml11Source(file=Path("$DATURE_DIR") / "config.toml")`` with ``DATURE_DIR=/etc/app`` previously produced ``/etc/app\config.toml``; ``expand_file_path`` now re-normalizes through ``pathlib.Path`` when the input was a ``Path``, yielding ``\etc\app\config.toml`` on Windows and ``/etc/app/config.toml`` on POSIX. ``str`` inputs are still returned verbatim so user-chosen separators are preserved. ([#84](https://github.com/reagento/dature/issues/84))
- Fix ``RemoteSource.resolve_location`` ignoring the source's ``prefix``: error messages for prefixed sources (e.g. ``VaultSource(prefix="app", ...)``) used to show only the field key without the rendered value, because ``_lookup_loaded`` was called with the schema-side ``field_path`` directly while ``_loaded_cache`` holds the raw pre-prefix data.
- Fix single-source ``dature.load(source, schema=...)`` (and the ``@load(source)`` decorator) ignoring ``dature.configure(...)`` and ``DATURE_*`` env defaults — only the multi-source path was running ``apply_source_config_defaults``. Notably affects ``VaultSource`` users who relied on global ``vault`` configuration with a single source.

### Docs

- Add documentation for ``RemoteSource`` and the contract for plugging in custom remote sources, with ``VaultSource`` as a worked example. Examples are runnable end-to-end against a live Vault container in the integration suite.

### Refactoring

- ``dature`` CLI now parses its own arguments through ``ArgparseSource``: the schema it loads into is built at runtime from the signature of ``load()`` via ``dataclasses.make_dataclass``, so CLI flags stay in sync with the public API automatically. ``main()`` no longer accepts an ``argv`` parameter — like ``ArgparseSource`` itself, it reads ``sys.argv`` directly. Bool actions registered with ``default=None`` are now suppressed from ``ArgparseSource`` output (treated as "unset", same as non-bool flags), so absence on the CLI falls back to the schema/dataclass default rather than emitting a literal ``None``. ([#84](https://github.com/reagento/dature/issues/84))

### Misc

- Move ``types-hvac`` out of the runtime ``vault`` extra into a new ``type-stubs`` extra so production installs of ``dature[vault]`` no longer pull typing stubs. mypy/pyright users opt in with ``pip install dature[vault,type-stubs]``.


## 0.17.1

### Bugfixes

- ``import dature`` no longer pulls in the optional ``json5`` package. Previously, ``dature.loaders.json5_`` imported ``json5.JsonIdentifier`` at module load time, so any project that depended on dature without the ``[json5]`` extra crashed with ``ModuleNotFoundError: No module named 'json5'`` on the very first ``from dature import ...``. The annotation is now resolved lazily under ``TYPE_CHECKING``.


## 0.17.0

### Features

- Set default ``file`` parameter to ``".env"`` in :class:`.EnvFileSource`. The class can now be instantiated without arguments: ``EnvFileSource()`` loads from ``.env`` in the current working directory. ([#envfile-default-dotenv](https://github.com/reagento/dature/issues/envfile-default-dotenv))
- Added automatic config file search in standard system locations.

  All `FileSource` subclasses (YamlSource, JsonSource, TomlSource, IniSource, EnvFileSource) now search for config files in:
  - `~/.config/` (Linux/macOS)
  - `/etc/` (Linux)
  - `/etc/xdg/` (Linux)
  - `%APPDATA%/` (Windows)

  Search is enabled by default. Can be configured globally via `dature.configure(loading={...})` or per-source via `search_system_paths` and `system_config_dirs` parameters.
- Added the ``V`` DSL for validation predicates: ``Annotated[int, (V >= 1) & (V <= 65535)]``, ``Annotated[str, V.len() >= 3]``, ``Annotated[list[str], V.unique_items() & V.each(V.len() >= 3)]``. Predicates compose via ``&``, ``|``, and ``~``. ``V.each(...)`` validates each element and reports the failing index in the field path (``tags.2``). ``V.check(func, error_message=...)`` is the escape hatch for arbitrary user predicates. ``V.root(func, error_message=...)`` replaces ``RootValidator`` for cross-field checks. Applying a predicate to an incompatible type (e.g. ``V.len()`` on ``int``) now raises ``ValidatorTypeError`` eagerly, before any configuration data is read.
- All concrete source classes (``EnvSource``, ``JsonSource``, ``Yaml11Source``, ``Yaml12Source``, ``Toml10Source``, ``Toml11Source``, ``IniSource``, ``Json5Source``, ``EnvFileSource``, ``DockerSecretsSource``, ``FileSource``) are now exported from ``dature`` directly.
- Environment variables in `Source(file=...)` are now expanded automatically in strict mode. Both directory paths (`$CONFIG_DIR/config.toml`) and file names (`config.$APP_ENV.toml`) are supported.
- Error messages for ``EnvSource`` and ``DockerSecretsSource`` now include the actual field value. ``EnvSource`` shows ``ENV 'VAR_NAME' = 'value'``; ``DockerSecretsSource`` shows the file content before the secret file path. Secret fields are not affected — their values remain hidden. The caret in error messages now points to the specific field's value within a JSON object, rather than the last occurrence of the same string.
- Error messages now render a caret (``^``) under every visible line of a multi-line value, not just single-line values — so the whole offending block is underlined at a glance. Introduces a new ``CaretSpan(start, end)`` type in ``dature.errors`` and replaces ``SourceLocation.caret: tuple[int, int] | None`` with ``SourceLocation.line_carets: list[CaretSpan] | None`` (parallel to ``line_content``). Per-line caret computation moves from the message renderer into ``Source.resolve_location`` via new classmethods ``_compute_line_carets``, ``_caret_for_key_line``, ``_nonwhitespace_span`` — subclasses can override for format-specific pointing.

  As a consequence, ``EnvSource`` and ``DockerSecretsSource`` error output format changes to match the rest of the sources (content line with ``├──`` + caret line + ``└──`` location line):

  - ``EnvSource``: ``└── ENV 'APP_PORT' = '0'`` → ``├── APP_PORT=0`` / ``│            ^`` / ``└── ENV 'APP_PORT'``. Multi-line env values are split across separate content lines, each with its own caret.
  - ``DockerSecretsSource``: ``├── 0`` → ``├── port = 0`` (content now shows ``secret_name = value`` instead of just the raw value).
- Made merge strategies pluggable via a `Protocol`-based class API.

  Built-in source-level strategies (`SourceLastWins`, `SourceFirstWins`, `SourceFirstFound`, `SourceRaiseOnConflict`) and field-level strategies (`FieldLastWins`, `FieldFirstWins`, `FieldAppend`, `FieldAppendUnique`, `FieldPrepend`, `FieldPrependUnique`) are now classes implementing public `Protocol`s — `SourceMergeStrategy` and `FieldMergeStrategy` respectively. They live under the new `dature.strategies` package and can be imported as building blocks for custom strategies.

  Source-level strategies receive `list[Source]` plus a `LoadCtx` helper, so they can iterate sources themselves, dispatch on source type (e.g. `isinstance(src, EnvSource)`), and decide when to load each one (FIRST_FOUND short-circuit is preserved). Custom strategies compose built-ins — e.g. `SourceLastWins()(files, ctx)` inside an `EnvOverrides` strategy that lays env data strictly on top of files.

  The public string API stays: `load(strategy="last_wins", field_merges={F.x: "append"})` continues to work exactly as before. Unknown strategy names now raise `DatureConfigError("invalid merge strategy: '...'. Available: ...")` with the list of valid names.

  Internal `MergeStrategyEnum`/`FieldMergeStrategyEnum` enums and the `load_sources`/`LoadedSources` helpers are removed; their logic moved into `LoadCtx.load()`. Callers that imported `dature.merging.strategy` directly need to switch to `dature.strategies`.

  Per-step debug logging (`Merge step N`, `State after step N`) and `LoadReport.field_origins` are now driven by a single primary entry point `LoadCtx.merge(source=..., base=..., op=...)`. Built-in strategies and custom strategies use the same call — origins are computed from per-step deltas, so any custom merge logic (including middle-pick / `EnvOverrides`-style with priorities) gets correct `field_origins` for free, without `isinstance` heuristics on the strategy class.
- ``LoadingConfig.system_config_dirs`` now holds the full platform-search policy directly: a ``Mapping[str, Iterable[Path | str]]`` keyed by ``sys.platform`` with XDG-compliant defaults. String entries expand ``$VAR``/``${VAR}``/``${VAR:-default}`` and ``~``; each entry is split by ``os.pathsep`` after expansion, so ``$XDG_CONFIG_DIRS=/a:/b`` yields two directories. Undefined environment variables without a fallback are skipped and a warning is logged. New public type alias ``dature.types.SystemConfigDirsArg``.

### Bugfixes

- Fixed ``apply_source_init_params`` leaking a stale ``FileFieldMixin._resolved_file_path`` cache: priming the cache (e.g. via ``repr(source)``) before ``load(...)`` no longer prevents ``search_system_paths`` / ``system_config_dirs`` overrides from taking effect.
- Fixed attribute name typo (``filecontent`` → ``file_content``) in ``raise_on_conflict`` merge strategy that caused ``AttributeError`` when conflicting fields were detected.
- ``EnvFileSource`` now honors ``search_system_paths`` and ``system_config_dirs`` (previously the system-path search was bypassed for ``.env`` files).
- ``load()`` no longer emits the "Merge-related parameters have no effect with a single source" warning when ``strategy`` is left at its default. Detection is now decoupled from the specific default strategy value — the warning fires when the user explicitly passes ``strategy``, regardless of which strategy was passed (the previous string-equality check incorrectly treated class-form defaults like ``SourceLastWins()`` as non-default).
- ``strategy="first_found"`` now correctly limits ``field_merges``, ``field_groups``, and the merged source's type loaders / error context to the single source it selected. Previously, combining ``first_found`` with ``field_groups`` triggered an internal pre-load that broke the strategy's documented short-circuit and silent-skip semantics — broken sources could surface errors instead of being skipped, validation errors could be attributed to the wrong file, and ``field_merges`` could aggregate over sources the strategy never picked.

### Docs

- Added a new "Loading" page to the Getting Started section that walks through common load-time errors (missing file, malformed source, type mismatch, missing required field, multiple errors) with their actual stderr output, plus a `skip_if_broken` recovery example.
- Improved documentation for Caching, Merge Rules, Configure, Custom Types, and Field Groups sections.
- Updated documentation to reflect the renaming of ``split_symbols`` to ``nested_sep`` parameter across all affected pages.
- Validation docs now use real runnable examples for every source format in the Error Format section (YAML, JSON, JSON5, TOML, INI, ENV, ENV file, Docker Secrets), plus new examples for multi-line and dataclass-typed values. Removed duplicated "Error Messages" section from the Introduction page.

### Refactoring

- Built-in validators (`Ge`, `Le`, `Gt`, `Lt`, `MinLength`, `MaxLength`, `RegexPattern`, `MinItems`, `MaxItems`, `UniqueItems`) now accept `value` as a positional argument: `Ge(1)` instead of `Ge(value=1)`. `RootValidator` now accepts `func` as a positional argument: `RootValidator(check)` instead of `RootValidator(func=check)`. `error_message` remains keyword-only in all validators.
- Deduplicated ``_find_nested_dataclasses`` into shared ``type_utils.find_nested_dataclasses``.
- Error message formatting helpers extracted from ``dature.errors.exceptions`` into a new ``dature.errors.message`` module. Exception classes now contain only data and delegate rendering to ``format_location`` / ``format_path``.
- Examples for docs in `examples/` dir now has `line-length = 80`
- Extracted retort factory methods from ``Source`` into free functions in ``sources/retort.py``. ``transform_to_dataclass`` is now a free function.
- Extracted shared ``resolve_mask_secrets`` logic from ``single.py`` and ``multi.py`` into ``loading/common.py``.
- Internal type hints now use `MergeStrategyEnum`/`FieldMergeStrategyEnum` instead of `MergeStrategyName`/`FieldMergeStrategyName` Literal aliases. Public API type hints remain unchanged.
- Moved ``_string_value_loaders`` and adaptix runtime imports out of ``dature.sources.base`` into ``dature.sources.retort``. ``string_value_loaders`` is now importable from ``dature.sources.retort``. Public API is unchanged.
- Recommended import style changed from `from dature import load, Source` to `import dature` with access via `dature.load()`, `dature.Source()`.
- Renamed ``_MergeConfig`` to ``MergeConfig``.
- Renamed ``display_name`` to ``format_name`` and ``display_label`` to ``location_label`` across all source classes and error types.
- Renamed ``metadata``/``source_meta`` parameters to ``source`` throughout the loading module.
- Renamed internal package ``sources_loader`` to ``sources`` (source classes) and ``loaders`` (type conversion). All public imports from ``dature`` are unchanged.
- Simplified ``config_paths``: ``get_system_config_dirs`` is now a generator yielding directories in priority order, private platform helpers inlined, internal ``iter_config_paths`` removed. ``find_config`` is the sole search primitive; ``sources.base`` uses it via a cached ``_resolved_file_path`` property (no more repeated filesystem probes on a single source). ``FileSource._load`` handles streams explicitly.
- Source user-facing attributes are no longer mutated during ``load()``. Load-level params are injected into source fields via ``_apply_source_init_params()`` before loading. ``MergeConfig`` is split into merge-specific settings and a ``SourceParams`` dataclass holding per-source defaults. ``load_raw()`` reads directly from ``self`` without parameters. The ``retorts`` cache is still populated lazily during loading.
- `Merge` class has been removed. Use `load()` with multiple `Source` arguments instead.
- `Source(file_=...)` has been renamed to `Source(file=...)`.
- ``SourceRaiseOnConflict`` now performs its conflict-detection pass internally instead of relying on ``multi.py``. The generic loader is fully strategy-agnostic; custom strategies can replicate the same behaviour via ``raise_on_conflict(ctx.loaded_raw_dicts(), ctx.loaded_source_ctxs(), ctx.dataclass_name, field_merge_paths=ctx.field_merge_paths)``. ``LoadCtx`` now exposes ``dataclass_name`` and ``field_merge_paths`` as public attributes for this purpose. As a side effect, when ``raise_on_conflict`` is combined with ``field_groups`` and both validations would fail, ``MergeConflictError`` now surfaces before ``FieldGroupError`` (previously the order was reversed); both errors require user action either way.
- ``apply_source_init_params`` is now invoked exactly once per source — inside ``MergeConfig.__post_init__`` — instead of being re-applied at each downstream call site (retort warmup, validating retort, ``LoadCtx.load``). The function moved to ``loading/merge_config.py``; ``MergeConfig.sources`` now stores prepared sources after construction.
- `configure()` now accepts dicts instead of dataclass instances: `masking={"mask": "***"}`, `error_display={"max_visible_lines": 5}`, `loading={"debug": True}`, `type_loaders={MyType: my_loader}`.

### Removals

- Removed `FieldGroup` dataclass from public API. Pass `field_groups` as `tuple[tuple[F[Config].field, ...], ...]` instead.
- Removed `MergeRule` dataclass from public API. Pass `field_merges` as `dict` mapping `F[Config].field` to a strategy string or callable instead.
- Removed `MergeStrategy` and `FieldMergeStrategy` enums from public API. Use string literals instead: `"last_wins"`, `"first_wins"`, `"first_found"`, `"raise_on_conflict"` for merge strategies; `"first_wins"`, `"last_wins"`, `"append"`, `"append_unique"`, `"prepend"`, `"prepend_unique"` for field merge strategies.
- Removed `TypeLoader` dataclass from public API. Pass `type_loaders` as `dict[type, Callable]` instead.
- Removed ``LoaderProtocol`` from ``dature.protocols``. Source classes now handle loading internally.
- Removed ``dature.config_paths.get_system_config_dirs``. System search directories are now fully defined in ``LoadingConfig.system_config_dirs`` (accessible as ``dature.config.loading.system_config_dirs`` at runtime).
- Removed `secret_field_names` and `mask_secrets` from the `Source` dataclass. Pass them to `dature.load()` instead — passing them to a `Source` constructor now raises `TypeError`.
- Removed the per-class validator API (``Ge``, ``Gt``, ``Lt``, ``Le``, ``MinLength``, ``MaxLength``, ``RegexPattern``, ``MinItems``, ``MaxItems``, ``UniqueItems``, ``RootValidator``) and ``ValidatorProtocol``. All validation must now go through ``V`` — see the `+v-dsl.feature` fragment. Default error messages for length-based predicates changed from ``"Value must have at least N characters"`` / ``"Value must have at least N items"`` to the unified ``"Value length must be greater than or equal to N"`` (override via ``.with_error_message(...)`` if needed).
- Renamed ``split_symbols`` parameter to ``nested_sep`` in :class:`.FlatKeySource` and all subclasses (``EnvSource``, ``EnvFileSource``, ``DockerSecretsSource``). The old parameter name is no longer supported.

### Misc

- Added unit tests for ``loading/context``, ``loading/source_loading``, ``masking/detection``, ``validators/base``, ``loaders/common``, ``loaders/base``.


## 0.16.0

### Features

- Reworked masking configuration: replaced `mask_char`, `min_visible_chars`, `min_length_for_partial_mask`, and `fixed_mask_length` with `mask`, `visible_prefix`, and `visible_suffix`. Default masking now fully redacts values as `<REDACTED>` instead of showing partial content.

### Docs

- Extracted all inline Python code blocks from docs into executable example files with assertions. Affected pages: `masking.md`, `why-not-pydantic-settings.md`, `why-not-dynaconf.md`, `why-not-hydra.md`.

### Misc

- Added coverage for test coverage tracking in CI.


## 0.15.3

### Features

- `Merge` now accepts `sources` as a positional argument: `Merge(Source(...), Source(...))`. ([#merge-positional-sources](https://github.com/reagento/dature/issues/merge-positional-sources))


## 0.15.2

### Bugfixes

- Fixed placeholder values in ``ByteSize`` and ``PaymentCardNumber`` examples that prevented them from running.

### Docs

- Fixed incorrect code examples in comparison docs (``Merge`` keyword args, ``MergeStrategy`` enum values, validator import paths). Replaced ``docs/changelog.md`` with a symlink to root ``CHANGELOG.md``.


## 0.15.1

### Features

- Switched to hatch-vcs for dynamic versioning from git tags and towncrier for changelog management. Removed PAT token dependency from all CI workflows.


# Changelog

## Unreleased

## 0.15.0

### Improvements
- Refactored and renamed the `load_metadata` function for better clarity and consistency.

### Docs
- Updated documentation across multiple files to reflect changes related to the `load_metadata` function.

## 0.14.4

### Docs
- Improved documentation for the "Why not Pydantic Settings" section.
- Updated the configuration of the documentation site.

## 0.14.3

### Docs
- Fixed issues in the documentation for improved clarity and accuracy.
- Updated the configuration for Read the Docs integration in the documentation.
- Updated the JavaScript configuration for Read the Docs.

## 0.14.2

### Fixes
- Corrected issues in the documentation related to JavaScript integration.

## 0.14.1

### Docs
- Updated documentation for clarity and consistency.
- Improved the CI workflow for better integration with documentation generation.
- Enhanced stylesheets for improved readability in documentation.
- Refactored documentation generation scripts for better maintainability.
- Resolved various issues in the documentation.

## 0.14.0

### Improvements
- Refactored error handling in the exceptions module to provide clearer messages.
- Enhanced the sources loader to improve performance and reliability.
- Updated validation examples to demonstrate new features and best practices.
- Improved error handling in the loading module to prevent crashes on invalid inputs.

### Fixes
- Resolved issues with error reporting in the validation module.
- Fixed bugs in the masking examples to ensure accurate functionality.
- Corrected various test cases to improve coverage and reliability.
- Addressed errors in the source loading process to enhance stability.
- Fixed errors related to loading configurations from different sources.

## 0.13.0

### Features
- Introduced a new strategy for configuration loading.

### Improvements
- Enhanced the `int_from_string` function to correctly cast boolean values to integers.
- Improved documentation for advanced configuration options.

### Fixes
- Updated the README to reflect recent changes and improvements.
- Addressed comments from Devin regarding code clarity and documentation.

## 0.12.4

### Fixes
- Ensured JSON5 support is now correctly required in the configuration loader.
- Resolved issues related to loading configurations from JSON5 files.

## 0.12.3

### Improvements
- Refactored the strict retort functionality for enhanced performance.
- Added a fallback mechanism for Read the Docs (RTD) to improve documentation accessibility.

### Fixes
- Resolved issues in various source loader files to ensure better compatibility and functionality.

## 0.12.2

### Improvements
- Removed duplicate error messages for better clarity.
- Eliminated unnecessary traceback information to streamline error reporting.

### Fixes
- Fixed the Read the Docs configuration in the CI workflow to ensure proper documentation generation.

## 0.12.1

### Improvements
- Enhanced the changelog generation process to ensure accurate updates.
- Updated documentation to include support for `timedelta` as a valid type.
- Resolved security issues to improve overall safety.

### Docs
- Corrected documentation tags for clarity and consistency.

### Features
- Added logging functionality to `dature`.
- Added Docker Secrets loader.
- Added `SecretStr`, `PaymentCardNumber`, and `ByteSize` special field types.
- Added secret masking in error messages (by field name and heuristic detection).
- Added ENV variable expansion in config values.
- Added field alias provider for flexible field name mapping.
- Added `configure()` for global masking, error display, and loading settings.
- Added `F` field path objects with field mapping support.
- Added field group support for merge rules.
- Added custom merge functions and merge strategies (`append`, `prepend`, `first_wins`, etc.).
- Added `skip_invalid` and `skip_broken` merge options (global and per-source).
- Added mypy plugin.

### Improvements
- Restructured source code into subpackages: `errors/`, `expansion/`, `fields/`, `loading/`, `masking/`, `merging/`.
- Restructured tests to mirror `src/` layout.
- Improved path finders for YAML, TOML, JSON, JSON5, and INI formats.
- Improved error formatting with source location context.
- Improved source loader base with better type safety.
- Improved ENV loader with strip and type handling.
- Skipped lint/test jobs on tag push in CI (already verified on main push).
- Improved CI configurations for better stability and reliability.

### Fixes
- Fixed various issues in the CI configuration.
- Resolved multiple bugs affecting functionality and stability.

### Docs
- Added documentation site (MkDocs + Material) with full coverage: getting started, features, advanced topics, API reference.
- Added `CHANGELOG.md` with AI-generated entries on PR creation.
- Added social cards, minify, 8-bit themed headings, and custom color scheme to docs.
- Added changelog workflow: AI generates changelog entries per PR, release job extracts them for GitHub Releases.
- Added CI support for tag push: `pypi-publish`, `github-release`, and `trigger-rtd` now run on tag events.
- Added `trigger-rtd` job supporting both `latest` (main) and `stable` (tag) RTD builds.
- Added version-bump, dependency-review, scorecard, and docs CI workflows.
- Added dependabot configuration.
- Added CODEOWNERS and SECURITY.md.
- Added comprehensive examples for all features.
- Slimmed down `README.md` in favor of documentation site.

