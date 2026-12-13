# dature — type-safe config loader for Python dataclasses

## Commands

- `uv run prek run -a` — lint + type check (ruff + mypy + pyright)
- `uv run pytest -q` — run tests
- `uv run pytest tests/path/to/test.py::TestClass::test_func -xvs` — single test
- `uv build` — build package

## Skills

Repository skills (`done`, `new-source`, `docs-example`) live in `.agents/skills/`; Claude Code reads them through symlinks in `.claude/skills/`.

The skills shipped to library users are `src/dature/_skills/` (installed with `dature skills install`); `tests/skills/test_bundled.py` guards their names and runs their Python blocks. Keep them in step with the public API. Their links in `.agents/skills/` and `.claude/skills/` are committed (relative symlinks) — do not add them to `.gitignore`.

## Architecture notes

There is no module map here on purpose: it follows from `ls src/dature`, and the public API from `src/dature/__init__.py`. What the code does not tell you:

- `Source` subclasses (`sources/`): `FileSource`, `FlatKeySource`, `RemoteSource`, `CliSource` in `sources/base/`. One module per format; a trailing underscore avoids stdlib clashes (`yaml_.py`, `json5_.py`).
- `typing.TYPE_CHECKING` is banned (ruff `banned-api`): resolve import cycles by refactoring.
- The `DATURE_*` bootstrap in `config.py` deliberately loads through `load(EnvSource)` (dogfooding). Do not rewrite it away from `load()`; its lazy imports and reentrancy guard are intentional.
- The `dature` CLI parses its own arguments with `ArgparseSource`, and its schema is derived from `load()`'s signature (`cli/parsing.py`), so new `load()` parameters need an entry in `CLI_LOAD_PARAMS` only if they are CLI-expressible.
- Tests mirror `src/dature/`. `tests/examples/` and `tests/recipes/` run every script under `docs/` and `examples/` as subprocesses; `tests/integration/` needs Docker and is marked `integration`. Fixtures: `tests/conftest.py` (`block_import` simulates a missing optional dependency), `tests/cli/conftest.py` (`run_cli`, `write_schema`, `cfg_file`).
- Test style: Arrange/Act/Assert separated by blank lines; assert exact output with `==` and check that the silent stream is empty.

## Rules

General rules (zero required deps, type hints, minimal public API, readable errors, Google-style docstrings) are in `.github/CONTRIBUTING.md`. In addition:

- Don't use `from __future__ import annotations` — Python 3.12+ supports `X | Y`, `list[int]`, etc. natively; quote forward references when needed
- **IMPORTANT:** for any refactoring, architectural change, or task touching multiple files — plan first: explore the codebase, then present the plan for approval before writing any code
- **IMPORTANT:** never finish without running the `done` skill (prek + tests + changelog check)
- **IMPORTANT:** every bugfix needs a regression test
- **IMPORTANT:** every change to `src/` needs a `changes/` fragment for towncrier
- **IMPORTANT:** tests that differ only in data must use `@pytest.mark.parametrize`, never separate methods
