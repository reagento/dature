# Merging: rules and pitfalls

Parameters, strategy names and examples are in the docs: https://dature.readthedocs.io/en/latest/basic/merging/ and https://dature.readthedocs.io/en/latest/advanced/merge-strategies/. This page only lists what is easy to get wrong.

- **Order is priority.** With the default `last_wins` the **last** source wins. Typical order, lowest to highest: defaults file, environment-specific file, secret store, environment variables. A source that must never be overridden goes first with `strategy="first_wins"`.
- **Each source is validated alone**, on the fields it provides, before merging. An override file therefore does not need to contain required fields. Required fields missing from *every* source are reported once, after merging.
- **Nested sections merge key by key; lists and scalars are replaced whole.** To combine lists use `field_merges={F[Config].tags: "append"}` (also `append_unique`, `prepend`, `prepend_unique`, `first_wins`, `last_wins`, or a callable that receives the values from all sources).
- **`first_found` skips unreadable sources, not wrong values.** A missing file or a parse error is skipped; a type error in the first readable source still fails.
- **Skipping flags do not rescue an empty load.** `skip_if_missing`, `skip_if_broken` and `skip_field_if_invalid` drop things, but if every source is skipped `load()` raises.
- **`field_groups=((F[C].host, F[C].port),)`** means the fields of a group must be overridden together by the same source, otherwise `FieldGroupError`. Use it for values that are meaningless apart.
- **There are no `[development]`/`[production]` sections.** Build the source list in plain Python (`config.{env}.yaml` with `skip_if_missing=True`) or use `when=dature.When(...)` on a source.
- **In decorator mode explicit constructor arguments beat all sources** (`Config(port=9090)`), which is handy in tests.
- A custom strategy is any object implementing `SourceMergeStrategy` (`dature.strategies.source`) or `FieldMergeStrategy` (`dature.strategies.field`).
