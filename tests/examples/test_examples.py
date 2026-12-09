from pathlib import Path

import pytest

from tests.example_helpers import (
    EXAMPLE_ROOTS,
    assert_script_stderr,
    assert_script_stdout,
    assert_script_succeeds,
    collect_scripts,
)

pytestmark = pytest.mark.examples

# Examples needing live infrastructure (e.g. Vault) are exercised by the integration
# suite under tests/integration/sources/ — keep them out of the generic runner.
# Note: t_string.py is covered by the .sh-wins rule — t_string.sh silently exits 0 on Python < 3.14.
_cases = collect_scripts(*EXAMPLE_ROOTS, exclude_dir_names={"remote"})


@pytest.mark.parametrize("script_path", _cases.success, ids=lambda p: p.name)
def test_example_execution(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_succeeds(script_path, dature_shim_dir)


@pytest.mark.parametrize("script_path", _cases.expected_stderr, ids=lambda p: p.name)
def test_example_expected_error(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_stderr(script_path, dature_shim_dir)


@pytest.mark.parametrize("script_path", _cases.expected_stdout, ids=lambda p: p.name)
def test_example_expected_stdout(script_path: Path, dature_shim_dir: Path) -> None:
    assert_script_stdout(script_path, dature_shim_dir)
