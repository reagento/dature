"""Run recipe examples (``docs/recipes_examples``) as subprocesses.

Same conventions as ``tests/examples`` (shared via ``tests.example_helpers``):
``.stdout``/``.stderr`` golden files, ``.sh`` scripts as the canonical entry point
for a ``.py`` of the same stem, and exit code 77 to report "not applicable on
this interpreter".

A recipe directory that contains a ``conftest.py`` is a pytest suite instead:
the whole directory is handed to ``pytest`` in a subprocess, so the recipe can
ship real test modules without a runner script of its own.
"""

import sys
from pathlib import Path

import pytest

from tests.example_helpers import (
    DOCS_RECIPES_DIR,
    assert_script_stderr,
    assert_script_stdout,
    assert_script_succeeds,
    build_env,
    collect_scripts,
    spawn_subprocess,
)

pytestmark = pytest.mark.recipes

# Directories with a conftest.py are pytest suites — run as a whole, not file by file.
_pytest_suite_dirs = sorted(p.parent for p in DOCS_RECIPES_DIR.rglob("conftest.py"))
_cases = collect_scripts(DOCS_RECIPES_DIR, exclude_dir_names={"sources"}, exclude_dirs=_pytest_suite_dirs)


@pytest.mark.parametrize("script_path", _cases.success, ids=lambda p: p.name)
def test_recipe_execution(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_succeeds(script_path, dature_shim_dir)


@pytest.mark.parametrize("script_path", _cases.expected_stderr, ids=lambda p: p.name)
def test_recipe_expected_error(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_stderr(script_path, dature_shim_dir)


@pytest.mark.parametrize("script_path", _cases.expected_stdout, ids=lambda p: p.name)
def test_recipe_expected_stdout(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_stdout(script_path, dature_shim_dir)


@pytest.mark.parametrize(
    "suite_dir",
    _pytest_suite_dirs,
    ids=lambda p: p.relative_to(DOCS_RECIPES_DIR).as_posix(),
)
def test_recipe_pytest_suite(suite_dir: Path) -> None:
    argv = [sys.executable, "-m", "pytest", str(suite_dir), "-q", "-p", "no:cacheprovider"]
    result = spawn_subprocess(argv, build_env(suite_dir / "conftest.py"))

    assert result.returncode == 0, (
        f"pytest suite {suite_dir} failed with {result.returncode}\n\n"
        f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
    )
