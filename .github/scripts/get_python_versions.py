"""Compute the Python version matrix for CI from pyproject.toml classifiers.

The ``Programming Language :: Python :: 3.X`` classifiers are the single source of truth
for supported Python versions. See .github/workflows/ci.yml::get-python-versions
for how the output is consumed.
"""

import json
import os
import re
import sys
import tomllib
from pathlib import Path

_CLASSIFIER_RE = re.compile(r"^Programming Language :: Python :: (3\.\d+)$")


def main() -> None:
    with Path("pyproject.toml").open("rb") as f:
        pyproject = tomllib.load(f)

    classifiers = pyproject["project"]["classifiers"]
    versions = [m.group(1) for c in classifiers if (m := _CLASSIFIER_RE.match(c))]
    if not versions:
        sys.exit("::error::No 'Programming Language :: Python :: 3.X' classifiers found in pyproject.toml")

    versions.sort(key=lambda v: int(v.split(".")[1]))

    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as f:
        f.write(f"versions={json.dumps(versions)}\n")


if __name__ == "__main__":
    main()
