---
name: new-source
description: Step-by-step checklist for adding a new Source type (file format, flat key=value store or remote service) to dature, from the class to tests, docs and the changelog fragment. Use when asked to add support for a new config format or backend.
---

# Adding a new Source

Ask for the format or service name first, then work through the steps. Plan before coding: this touches several files.

1. **Source class** — `src/dature/sources/<name>_.py` (trailing underscore avoids stdlib clashes).
   - Choosing the base class and its interface (`format_name`, `location_label`, `_load_file`, `_fetch`, ...) is the same as for a custom source: see [custom sources](https://dature.readthedocs.io/en/stable/advanced/custom_sources/index.md). A built-in source adds the points below.
   - Import the optional dependency **inside** the method that needs it, never at module level; use `_deps.py` for the "pip install" message.
   - `FlatKeySource` with custom error locations: override `resolve_location(self, *, field_path, file_content, nested_conflict, input_value=None)` as an instance method; compute carets with `self._compute_line_carets(...)` and assign them to `SourceLocation.line_carets`; for format-specific carets override `_caret_for_key_line` or `_find_value_in_line`.
2. **Line index** (if the format can point at lines) — in the same module, as described in [custom sources](https://dature.readthedocs.io/en/stable/advanced/custom_sources/index.md). Reference implementations: `sources/yaml_.py`, `sources/toml_.py`.
3. **Optional dependency** — add an extra to `[project.optional-dependencies]` in `pyproject.toml` (`<name> = ["<package>>=<version>"]`).
4. **Public export** — import the class in `src/dature/__init__.py` and add it to `__all__`. This is the public contract: confirm with the user first.
5. **Tests** — `tests/sources/test_<name>_.py`: happy path, missing optional dependency (`block_import` fixture), file not found, the all-types fixture (`EXPECTED_ALL_TYPES`/`AllPythonTypesCompact`) as unit and integration. Mirror `tests/sources/test_yaml12_.py`. Use `@pytest.mark.parametrize` for data-only variations.
6. **Integration tests** (source talks to a service) — `tests/integration/sources/<name>/` with a testcontainers fixture in `conftest.py` and `test_<name>_.py`. Declare it in `[tool.dature.ci.integration-jobs]` of `pyproject.toml`; `.github/scripts/get_integration_jobs.py` fails CI otherwise. Set `extras` only when the client library needs a cross-major-version matrix.
7. **Docs** — a page under `docs/advanced/remote/` for remote sources, or the row in the formats table (`docs/index.md`, `docs/introduction.md`) for files; add it to `mkdocs.yml` nav and the `llmstxt` section; extend `docs/api-reference.md`. Examples follow the `docs-example` skill.
8. **Bundled skills** — add the class and its extra to the "Sources at a glance" section of `src/dature/_skills/dature/SKILL.md` (`tests/skills/test_bundled.py` checks that mentioned names exist, not that new ones are listed).
9. **Changelog fragment** — `changes/+add-<name>-source.feature.md`.

Finish with the `done` skill.
