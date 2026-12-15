"""The skills in ``src/dature/_skills`` are hand-written prose about the public API; these tests fail when it drifts."""

import importlib
import re
import sys
from pathlib import Path

import pytest

from tests.example_helpers import build_env, spawn_subprocess

SKILLS_DIR = Path(__file__).parents[2] / "src" / "dature" / "_skills"
MAX_DESCRIPTION_LENGTH = 1024
DOTTED_NAME = re.compile(r"\bdature(?:\.[A-Za-z_]\w*)+")
PYTHON_BLOCK = re.compile(r"^```python\n(.*?)^```", re.DOTALL | re.MULTILINE)

SKILL_FILES = sorted(SKILLS_DIR.glob("*/SKILL.md"))
MARKDOWN_FILES = sorted(SKILLS_DIR.rglob("*.md"))
PYTHON_BLOCKS = [
    (f"{path.relative_to(SKILLS_DIR).as_posix()}#{index}", match.group(1))
    for path in MARKDOWN_FILES
    for index, match in enumerate(PYTHON_BLOCK.finditer(path.read_text(encoding="utf-8")))
]


def _resolves(dotted: str) -> bool:
    """True when ``dature.a.b`` is an importable module, or an attribute chain on one."""
    parts = dotted.split(".")
    for split in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:split]))
        except ImportError:
            continue
        for attr in parts[split:]:
            if not hasattr(obj, attr):
                return False
            obj = getattr(obj, attr)
        return True
    return False


@pytest.mark.parametrize("skill", SKILL_FILES, ids=lambda p: p.parent.name)
def test_skill_can_be_loaded_by_a_client(skill: Path):
    """A client silently ignores a skill whose name differs from its folder or whose description is unusable."""
    frontmatter = skill.read_text(encoding="utf-8").split("---\n")[1]
    meta = dict(line.split(": ", 1) for line in frontmatter.splitlines() if ": " in line and line[0] != " ")

    assert meta["name"] == skill.parent.name
    assert 0 < len(meta["description"]) <= MAX_DESCRIPTION_LENGTH


@pytest.mark.parametrize("path", MARKDOWN_FILES, ids=lambda p: p.relative_to(SKILLS_DIR).as_posix())
def test_mentioned_dature_names_exist(path: Path):
    names = set(DOTTED_NAME.findall(path.read_text(encoding="utf-8")))
    names -= {name for name in names if name.startswith("dature.readthedocs")}  # a host name, not an attribute

    assert sorted(name for name in names if not _resolves(name)) == []


@pytest.mark.examples
@pytest.mark.parametrize(("block_id", "code"), PYTHON_BLOCKS, ids=[block_id for block_id, _ in PYTHON_BLOCKS])
def test_python_blocks_run(block_id: str, code: str, tmp_path: Path):
    script = tmp_path / "block.py"
    script.write_text(code, encoding="utf-8")

    result = spawn_subprocess([sys.executable, str(script)], build_env(script))

    assert (result.returncode, result.stderr) == (0, ""), block_id
