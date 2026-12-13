---
name: docs-example
description: Conventions for the runnable examples under docs/examples and docs/recipes_examples in dature — golden .stdout/.stderr files, .sh over .py, snippet markers for mkdocs, placeholders and the skip exit code. Use when adding or changing a documentation page that shows code, or when an examples test fails.
---

# Documentation examples

Every code block on a docs page is a real file that CI executes (`tests/examples/test_examples.py`, `tests/recipes/test_recipes.py`, harness in `tests/example_helpers.py`). Pages include them with `--8<-- "docs/examples/<area>/<file>.py:example"`; never paste code into Markdown.

## Layout

- `docs/examples/<area>/<topic>/<name>.py` — the script; data files go to a sibling `sources/` directory, files shared between pages to `docs/examples/shared/`.
- Wrap the part shown on the page in `# --8<-- [start:example]` / `# --8<-- [end:example]`. Setup that readers need not see (the `SOURCES_DIR`/`SHARED_DIR` constants) stays above the start marker.
- Use `assert` for the expected result: a page claiming something works must be backed by an assertion.

## How a script is judged

| Next to the script | Meaning |
|--------------------|---------|
| nothing | must exit `0` with no requirement on output |
| `<name>.stdout` | exits `0` and stdout equals the file (trailing whitespace and path separators normalised) |
| `<name>.stderr` | must exit non-zero and stderr equals the file — used to show real error output |
| `<name>.sh` | the shell script is the entry point and the `.py` with the same stem is **not** run directly; use it for CLI examples (`dature ...` resolves to the project source through a shim) |

Placeholders usable in golden files: `{SOURCES_DIR}` (the script's `sources/` directory with a trailing separator), `{SHARED_DIR}`, `{PROJECT_SRC}`, `{SCRIPT_PATH}`. Tracebacks in `.stderr` files contain `{SCRIPT_PATH}` and line numbers, so editing the script above the failing call changes them.

## Rules

- Exit code `77` means "not applicable on this interpreter" and becomes a pytest skip (for example t-string examples on Python < 3.14).
- Examples under `remote/` need live services and are excluded from the generic runner; they run in `tests/integration/sources/`.
- Scripts may write scratch files only to `"$TMPDIR"`.
- Generate a golden file by running the script once and reviewing the output; never edit it by hand to make a test pass.
- Keep mypy/pyright quiet: `docs/` is type-checked, with relaxed rules configured in `pyproject.toml` for `docs.examples.*`.

## Check

```bash
uv run pytest tests/examples -q -k <name>
uv run pytest tests/recipes -q            # recipes need the `recipes` dependency group
```

Then run the `done` skill.
