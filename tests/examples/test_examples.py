from pathlib import Path

import pytest

from tests.example_helpers import (
    EXAMPLE_ROOTS,
    ScriptResult,
    normalize_output,
    resolve_placeholders,
    run_script,
)

# An example reports "not applicable on this interpreter" with exit code 77
# (the Automake convention). The runner turns that into a pytest skip, so
# version-specific knowledge stays inside the example.
_SKIP_EXIT_CODE = 77


def _run(script_path: Path, shim_dir: Path) -> ScriptResult:
    result = run_script(script_path, shim_dir=shim_dir)
    if result.returncode == _SKIP_EXIT_CODE:
        pytest.skip(result.stderr.strip() or f"{script_path.name} is not supported on this interpreter")
    return result


# When a .sh file shares stem and parent with a .py file, the .sh is the
# canonical entry point (it usually invokes the .py with realistic args).
# Skip the .py from direct execution to avoid double-running with mismatched argv.
# Note: t_string.py is covered by this — t_string.sh silently exits 0 on Python < 3.14.
_sh_stems = {p.with_suffix("") for root in EXAMPLE_ROOTS for p in root.rglob("*.sh")}

# Examples needing live infrastructure (e.g. Vault) are exercised by the integration
# suite under tests/integration/sources/ — keep them out of the generic runner.
_INFRA_DIRS = {"remote"}

example_scripts = sorted(
    p
    for root in EXAMPLE_ROOTS
    for p in (*root.rglob("*.py"), *root.rglob("*.sh"))
    if (p.suffix == ".sh" or p.with_suffix("") not in _sh_stems) and not _INFRA_DIRS.intersection(p.parts)
)

_error_scripts = [s for s in example_scripts if s.with_suffix(".stderr").exists()]
_stdout_scripts = [s for s in example_scripts if s.with_suffix(".stdout").exists()]
_success_scripts = [s for s in example_scripts if s not in _error_scripts and s not in _stdout_scripts]


@pytest.mark.parametrize("script_path", _success_scripts, ids=lambda p: p.name)
def test_example_execution(script_path: Path, dature_shim_dir: Path) -> None:
    result = _run(script_path, dature_shim_dir)
    assert result.returncode == 0, f"Script {script_path.name} failed!\n\nstderr:\n{result.stderr}"


@pytest.mark.parametrize("script_path", _error_scripts, ids=lambda p: p.name)
def test_example_expected_error(script_path: Path, dature_shim_dir: Path) -> None:
    result = _run(script_path, dature_shim_dir)
    assert result.returncode != 0, f"Script {script_path.name} should have failed but exited with 0"

    expected = resolve_placeholders(script_path.with_suffix(".stderr").read_text(), script_path)
    assert normalize_output(expected.strip()) == normalize_output(result.stderr.strip()), (
        f"Script {script_path.name} stderr mismatch.\n\n"
        f"Expected:\n{expected.strip()}\n\nActual stderr:\n{result.stderr}"
    )


@pytest.mark.parametrize("script_path", _stdout_scripts, ids=lambda p: p.name)
def test_example_expected_stdout(script_path: Path, dature_shim_dir: Path) -> None:
    result = _run(script_path, dature_shim_dir)
    assert result.returncode == 0, (
        f"Script {script_path.name} failed (returncode={result.returncode})\n\nstderr:\n{result.stderr}"
    )

    expected = resolve_placeholders(script_path.with_suffix(".stdout").read_text(), script_path)
    assert normalize_output(expected.strip()) == normalize_output(result.stdout.strip()), (
        f"Script {script_path.name} stdout mismatch.\n\n"
        f"Expected:\n{expected.strip()}\n\nActual stdout:\n{result.stdout}"
    )
