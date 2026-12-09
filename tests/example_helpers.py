"""Shared infrastructure for running ``examples/`` scripts as subprocesses in tests."""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

import pytest

# An example reports "not applicable on this interpreter" with exit code 77
# (the Automake convention); version-specific knowledge stays inside the example.
SKIP_EXIT_CODE = 77

EXAMPLES_DIR = Path(__file__).parent.parent / "examples"
DOCS_EXAMPLES_DIR = Path(__file__).parent.parent / "docs" / "examples"
DOCS_RECIPES_DIR = Path(__file__).parent.parent / "docs" / "recipes_examples"
EXAMPLE_ROOTS = (EXAMPLES_DIR, DOCS_EXAMPLES_DIR)
PROJECT_SRC = Path(__file__).parent.parent / "src"

_IS_POSIX = hasattr(os, "posix_spawn")


@dataclass
class ScriptResult:
    returncode: int
    stdout: str
    stderr: str


def spawn_subprocess(argv: list[str], env: dict[str, str]) -> ScriptResult:
    """Run ``argv``, capture stdout/stderr/returncode.

    On POSIX, uses ``os.posix_spawn`` to avoid macOS fork() segfaults; on Windows,
    falls back to ``subprocess.run``.
    """
    if not _IS_POSIX:
        result = subprocess.run(argv, capture_output=True, text=True, env=env, check=False)  # noqa: S603
        return ScriptResult(result.returncode, result.stdout, result.stderr)

    stdout_r, stdout_w = os.pipe()
    stderr_r, stderr_w = os.pipe()
    file_actions = [
        (os.POSIX_SPAWN_CLOSE, 0),
        (os.POSIX_SPAWN_DUP2, stdout_w, 1),
        (os.POSIX_SPAWN_DUP2, stderr_w, 2),
    ]
    pid = os.posix_spawn(argv[0], argv, env, file_actions=file_actions)
    os.close(stdout_w)
    os.close(stderr_w)

    with os.fdopen(stdout_r) as f:
        stdout = f.read()
    with os.fdopen(stderr_r) as f:
        stderr = f.read()
    _, wait_status = os.waitpid(pid, 0)
    return ScriptResult(os.waitstatus_to_exitcode(wait_status), stdout, stderr)


def build_env(script_path: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, [str(script_path.parent), str(PROJECT_SRC), env.get("PYTHONPATH", "")]),
    )
    env["PYTHONIOENCODING"] = "utf-8"
    # Pass the current Python executable path for use in shell scripts
    env["PYTHON"] = sys.executable
    # Example scripts write scratch files to "$TMPDIR"; it is unset on Linux CI runners
    # (would resolve to "/"), so fall back to the platform temp dir.
    env.setdefault("TMPDIR", tempfile.gettempdir())
    return env


def run_script(
    script_path: Path,
    *,
    shim_dir: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> ScriptResult:
    """Run a ``.py`` or ``.sh`` example script and capture its output.

    ``shim_dir`` is required for ``.sh`` files (provides the ``dature`` CLI shim
    on PATH) and ignored for ``.py``. ``extra_env`` is merged on top of the
    script's default environment.
    """
    env = build_env(script_path)
    if extra_env:
        env.update(extra_env)

    if script_path.suffix == ".sh":
        if shim_dir is None:
            msg = "shim_dir is required for .sh scripts"
            raise ValueError(msg)
        env["PATH"] = str(shim_dir) + os.pathsep + env.get("PATH", "")
        bash = shutil.which("bash") or "/bin/bash"
        cmd = f"cd {shlex.quote(str(script_path.parent))} && exec {shlex.quote(bash)} {shlex.quote(str(script_path))}"
        return spawn_subprocess([bash, "-c", cmd], env)
    return spawn_subprocess([sys.executable, str(script_path)], env)


def make_dature_shim(directory: Path) -> Path:
    """Create a ``dature`` CLI shim in *directory* and return the directory.

    ``.sh`` scripts get this directory prepended to ``PATH`` so the console
    script under test resolves to the project source instead of an installed
    copy.
    """
    shim = directory / "dature"
    shim.write_text(f'#!/usr/bin/env bash\nexec "{sys.executable}" -m dature.cli "$@"\n')
    shim.chmod(0o755)
    return directory


def resolve_placeholders(template: str, script_path: Path) -> str:
    sources_dir = str(script_path.parent / "sources") + os.sep
    shared_dir = str(script_path.parents[2] / "shared") + os.sep
    project_src = str(PROJECT_SRC) + os.sep
    return (
        template.replace("{SOURCES_DIR}", sources_dir)
        .replace("{SHARED_DIR}", shared_dir)
        .replace("{PROJECT_SRC}", project_src)
        .replace("{SCRIPT_PATH}", str(script_path))
    )


@dataclass(frozen=True)
class ScriptCases:
    """Example scripts split by how their result is verified."""

    success: list[Path]
    expected_stderr: list[Path]
    expected_stdout: list[Path]


def collect_scripts(
    *roots: Path,
    exclude_dir_names: Collection[str] = (),
    exclude_dirs: Collection[Path] = (),
) -> ScriptCases:
    """Find runnable ``.py``/``.sh`` examples under ``roots``.

    When a ``.sh`` file shares stem and parent with a ``.py`` file, the ``.sh`` is the
    canonical entry point (it usually invokes the ``.py`` with realistic args), so the
    ``.py`` is not run directly. Files with a directory named in ``exclude_dir_names``
    (relative to their root) or located under one of ``exclude_dirs`` are skipped.
    A ``.stderr`` / ``.stdout`` golden file next to a script selects how it is checked.
    """
    sh_stems = {p.with_suffix("") for root in roots for p in root.rglob("*.sh")}
    scripts = sorted(
        p
        for root in roots
        for p in (*root.rglob("*.py"), *root.rglob("*.sh"))
        if (p.suffix == ".sh" or p.with_suffix("") not in sh_stems)
        and not set(exclude_dir_names).intersection(p.relative_to(root).parts)
        and not any(d in p.parents for d in exclude_dirs)
    )
    expected_stderr = [s for s in scripts if s.with_suffix(".stderr").exists()]
    expected_stdout = [s for s in scripts if s.with_suffix(".stdout").exists()]
    success = [s for s in scripts if s not in expected_stderr and s not in expected_stdout]
    return ScriptCases(success, expected_stderr, expected_stdout)


def run_example(script_path: Path, shim_dir: Path) -> ScriptResult:
    """Run a script; exit code 77 (Automake "skipped") becomes a pytest skip."""
    result = run_script(script_path, shim_dir=shim_dir)
    if result.returncode == SKIP_EXIT_CODE:
        pytest.skip(result.stderr.strip() or f"{script_path.name} is not supported on this interpreter")
    return result


def assert_script_succeeds(script_path: Path, shim_dir: Path) -> None:
    result = run_example(script_path, shim_dir)
    assert result.returncode == 0, f"Script {script_path.name} failed!\n\nstderr:\n{result.stderr}"


def assert_script_stderr(script_path: Path, shim_dir: Path) -> None:
    result = run_example(script_path, shim_dir)
    assert result.returncode != 0, f"Script {script_path.name} should have failed but exited with 0"

    expected = resolve_placeholders(script_path.with_suffix(".stderr").read_text(), script_path)
    assert normalize_output(expected.strip()) == normalize_output(result.stderr.strip()), (
        f"Script {script_path.name} stderr mismatch.\n\n"
        f"Expected:\n{expected.strip()}\n\nActual stderr:\n{result.stderr}"
    )


def assert_script_stdout(script_path: Path, shim_dir: Path) -> None:
    result = run_example(script_path, shim_dir)
    assert result.returncode == 0, (
        f"Script {script_path.name} failed (returncode={result.returncode})\n\nstderr:\n{result.stderr}"
    )

    expected = resolve_placeholders(script_path.with_suffix(".stdout").read_text(), script_path)
    assert normalize_output(expected.strip()) == normalize_output(result.stdout.strip()), (
        f"Script {script_path.name} stdout mismatch.\n\n"
        f"Expected:\n{expected.strip()}\n\nActual stdout:\n{result.stdout}"
    )


def assert_silent_success(script_path: Path, extra_env: dict[str, str]) -> None:
    """Run a script against live infrastructure: exit 0 and no output at all."""
    result = run_script(script_path, extra_env=extra_env)
    assert result.returncode == 0, f"{script_path.name} failed:\nstderr:\n{result.stderr}"
    assert result.stderr == ""
    assert result.stdout == ""


def normalize_output(text: str) -> str:
    r"""Strip trailing whitespace and collapse path separators.

    Golden files are authored with POSIX-style ``/``; on Windows actual
    output uses ``\`` (or ``\\`` inside JSON-encoded strings). Replace
    both forms with ``/`` on both sides so comparisons are cross-platform.
    Order matters: drop ``\\`` first (otherwise ``\\`` becomes ``//``).
    """
    text = text.replace("\\\\", "/").replace("\\", "/")
    return "\n".join(line.rstrip() for line in text.splitlines())
