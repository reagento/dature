"""Merge a freshly generated document into the file that is already on disk.

A second ``generate-defaults`` run must not throw away what somebody filled in
since the first one.  The existing file is parsed back into plain mappings by a
reader per format (the inverse of the writers in :mod:`dature.generation.writers`)
and laid over the new document:

- a key the schemas still produce keeps the value found in the file when it is
  *filled* (see :func:`is_filled`); an empty one is replaced by the current default
  or placeholder;
- a key the schemas produce and the file lacks is added with its default;
- a key only the file has is dropped when it is empty — it was a placeholder of an
  earlier run — and kept, with a warning, when somebody gave it a value.
"""

import json
import re
from collections.abc import Callable, Mapping
from configparser import ConfigParser
from typing import Any, Final

from dature._deps import require_dep
from dature.generation.tree import Leaf, Node, Section
from dature.generation.writers import Format, is_required

type Reader = Callable[[str], Mapping[str, Any]]
type Warn = Callable[[str], None]


class ExistingFileError(ValueError):
    """The file to merge into cannot be parsed in the format its name claims."""


def is_filled(value: Any) -> bool:  # noqa: ANN401
    """Whether somebody put a value here.

    ``None`` and a blank string are what a placeholder looks like in any format
    (``null``, ``KEY=``, ``key = ""``, an empty table cell). Everything else —
    ``false``, ``0``, ``[]`` — is a value somebody chose and is never overwritten.
    """
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def _is_blank(value: Any) -> bool:  # noqa: ANN401
    """:func:`is_filled` negated, plus empty containers: a stale ``[]`` default must not outlive its field."""
    return not is_filled(value) or (isinstance(value, (list, tuple, dict)) and not value)


def _read_env(text: str) -> Mapping[str, Any]:
    """Parse ``KEY=value`` lines the way ``EnvFileSource`` does.

    The text of a value is kept verbatim: the writer escapes a newline as ``\\n`` and the loader
    reads that back as the two characters, so writing them again changes nothing.
    """
    pairs: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":  # noqa: PLR2004
            value = value[1:-1]
        pairs[key.strip()] = value
    return pairs


def _read_json(text: str) -> Mapping[str, Any]:
    return json.loads(text)  # type: ignore[no-any-return]


def _read_json5(text: str) -> Mapping[str, Any]:
    require_dep("json5", "json5")
    import json5  # noqa: PLC0415

    return json5.loads(text)  # type: ignore[no-any-return]


def _read_yaml(text: str) -> Mapping[str, Any]:
    require_dep("ruamel.yaml", "yaml")
    from ruamel.yaml import YAML  # noqa: PLC0415

    return YAML().load(text) or {}


def _read_toml(text: str) -> Mapping[str, Any]:
    require_dep("toml_rs", "toml")
    import toml_rs  # noqa: PLC0415

    return toml_rs.loads(text)


def _read_ini(text: str) -> Mapping[str, Any]:
    """Parse sections back into a nested mapping — the inverse of how ``render_ini`` joins names with ``.``."""
    parser = ConfigParser(interpolation=None)
    parser.optionxform = str  # type: ignore[assignment, method-assign]
    parser.read_string(text)

    result: dict[str, Any] = {}
    for name in parser.sections():
        target = result
        for part in name.split("."):
            target = target.setdefault(part, {})
        target.update(parser[name])
    return result


_UNESCAPED_PIPE: Final = re.compile(r"(?<!\\)\|")
_MD_KEY_COLUMN: Final = 0
_MD_DEFAULT_COLUMN: Final = 3


def _read_markdown(text: str) -> Mapping[str, Any]:
    """Read ``Key`` and ``Default`` out of the table; the other columns are derived from the schemas."""
    pairs: dict[str, Any] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in _UNESCAPED_PIPE.split(line.removeprefix("|"))]
        if cells and cells[-1] == "":
            cells.pop()  # what follows the closing pipe
        if not cells or not cells[_MD_KEY_COLUMN]:
            continue
        key = cells[_MD_KEY_COLUMN]
        if key == "Key" or set(key) <= set("-: "):  # the header row and its separator
            continue
        pairs[key] = cells[_MD_DEFAULT_COLUMN] if len(cells) > _MD_DEFAULT_COLUMN else ""
    return pairs


READERS: Final[dict[str, Reader]] = {
    "env": _read_env,
    "json": _read_json,
    "json5": _read_json5,
    "yaml": _read_yaml,
    "toml": _read_toml,
    "ini": _read_ini,
    "markdown": _read_markdown,
}


def read_existing(fmt: Format, text: str) -> Mapping[str, Any]:
    """Parse the file being merged into; raises :class:`ExistingFileError` when it is not valid *fmt*."""
    reader = READERS[fmt.name]
    try:
        data = reader(text)
    except ImportError:  # a missing optional dependency is reported as it is
        raise
    except Exception as exc:
        msg = f"cannot read the existing {fmt.name} file: {type(exc).__name__}: {exc}"
        raise ExistingFileError(msg) from exc

    if not isinstance(data, Mapping):
        msg = f"cannot read the existing {fmt.name} file: its top level must be a mapping of keys"
        raise ExistingFileError(msg)
    return data


def merge_document(document: Section, existing: Mapping[str, Any], *, on_warning: Warn) -> Section:
    """Lay the values found in *existing* over *document*; see the module docstring for the rules."""
    children = _merge_children(document.children, existing, (), on_warning)
    return Section(children=children, doc=document.doc, schema=document.schema)


def _merge_children(
    produced: dict[str, Node],
    existing: Mapping[str, Any],
    path: tuple[str, ...],
    warn: Warn,
) -> dict[str, Node]:
    result: dict[str, Node] = {}
    for key, node in produced.items():
        result[key] = _merge_node(node, existing[key], (*path, key), warn) if key in existing else node

    for key, value in existing.items():
        if key in produced:
            continue
        if (kept := _keep_extra(value, (*path, str(key)), warn)) is not None:
            result[str(key)] = kept
    return result


def _merge_node(node: Node, value: Any, path: tuple[str, ...], warn: Warn) -> Node:  # noqa: ANN401
    if isinstance(node, Section):
        if isinstance(value, Mapping):
            return Section(
                children=_merge_children(node.children, value, path, warn),
                doc=node.doc,
                schema=node.schema,
            )
        if is_filled(value):
            warn(f"{'.'.join(path)}: the file holds a single value where the schemas have nested keys — replaced")
        return node

    # A mapping here is a value too: a ``dict`` field is written as one.
    if not is_filled(value):
        return node
    return Leaf(value=value, type_repr=node.type_repr, doc=node.doc, required=is_required(node))


def _keep_extra(value: Any, path: tuple[str, ...], warn: Warn) -> Node | None:  # noqa: ANN401
    """The node for a key the schemas do not produce, or ``None`` when there is nothing worth keeping."""
    if isinstance(value, Mapping):
        children: dict[str, Node] = {}
        for key, item in value.items():
            if (kept := _keep_extra(item, (*path, str(key)), warn)) is not None:
                children[str(key)] = kept
        return Section(children=children) if children else None

    if _is_blank(value):
        return None
    warn(f"{'.'.join(path)}: no longer produced by the schemas but holds a value — kept")
    return Leaf(value=value, type_repr="")
