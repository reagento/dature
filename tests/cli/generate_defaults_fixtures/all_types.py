"""A schema with every basic Python type, shared with the examples (``AllPythonTypesCompact``).

The class has no defaults, so every field is generated as a placeholder — the point is
that each writer renders each annotation, in every output format.
"""

from dature import IniSource, JsonSource, load
from examples.all_types_dataclass import AllPythonTypesCompact


def build():
    return load(
        JsonSource(file="c.json"),
        IniSource(file="c.ini", prefix="app"),
        schema=AllPythonTypesCompact,
    )
