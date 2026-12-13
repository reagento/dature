"""Compute the adaptix version matrix for CI.

Picks the latest release per branch (e.g. ``3.0.0b``, ``3.1``) of adaptix 3.x from PyPI
that satisfies the constraint declared in pyproject.toml. See
.github/workflows/ci.yml::get-adaptix-versions for how the output is consumed.
"""

import json
import os
import re
import tomllib
import urllib.request
from pathlib import Path

from packaging.specifiers import SpecifierSet
from packaging.version import Version


def _adaptix_specifier() -> SpecifierSet:
    """Parse the adaptix version constraint from pyproject.toml dependencies."""
    with Path("pyproject.toml").open("rb") as f:
        pyproject = tomllib.load(f)

    deps = pyproject.get("project", {}).get("dependencies", [])
    # Find 'adaptix>=3.0.0b11' and extract the specifier
    raw_spec = next((d for d in deps if d.startswith("adaptix")), "adaptix>=0")
    return SpecifierSet(raw_spec.replace("adaptix", "").strip())


def _fetch_versions() -> list[str]:
    """Non-yanked adaptix 3.x versions from PyPI, sorted ascending."""
    with urllib.request.urlopen("https://pypi.org/pypi/adaptix/json") as response:
        data = json.loads(response.read())

    versions = [
        v for v, info in data["releases"].items() if v.startswith("3.") and not any(r.get("yanked") for r in info)
    ]
    versions.sort(key=Version)
    return versions


def _latest_per_branch(versions: list[str]) -> list[str]:
    """Keep only the latest patch/beta per branch."""
    grouped: dict[str, str] = {}
    for v in versions:
        # Group by prefix (strip the trailing part: .1 or b11)
        prefix = re.sub(r"(?<=[a-z])[0-9]+$|(?<=\.)[0-9]+$", "", v)
        grouped[prefix] = v
    return list(grouped.values())


def main() -> None:
    spec = _adaptix_specifier()
    final_versions = [v for v in _latest_per_branch(_fetch_versions()) if Version(v) in spec]

    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as f:
        f.write(f"versions={json.dumps(final_versions)}\n")


if __name__ == "__main__":
    main()
