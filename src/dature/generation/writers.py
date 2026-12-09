"""Serialize a named document tree into a config file of a given format.

Every writer takes the same :class:`~dature.generation.tree.Section` (already
renamed by :mod:`dature.generation.naming`) plus a header naming the schemas it
came from, and returns text.  :class:`Format` keeps everything about one file
format in one place: the extensions it claims, the source formats that read it
back, and its writer.

The document itself is written by the format's own library — ``json``,
``toml_rs``, ``configparser``, ``ruamel.yaml`` and ``json-five`` — from the
plain mapping :func:`_plain` builds, so no library's syntax is re-derived here.
Only comments are ours: ``ruamel.yaml`` and ``json-five`` write them natively,
while for the line-oriented formats :func:`_annotate` inserts them afterwards.
Two pieces of metadata may sit next to a key: a ``field(doc=...)`` description
and a ``required: <type>`` marker for a field without a default. JSON has no
comments, so its required fields are written as ``null`` and descriptions drop.
"""

import json
import math
import re
from collections.abc import Callable
from configparser import ConfigParser
from dataclasses import dataclass
from datetime import time
from io import StringIO
from pathlib import Path
from typing import Any, Final

from dature._deps import require_dep
from dature.generation.tree import Leaf, Node, Required, Section

type Renderer = Callable[..., str]
"""``render(section, *, header)`` — the tree is already named and, for a flat format, flattened."""


@dataclass(frozen=True, slots=True)
class Format:
    """File format selected by ``--output``'s name."""

    name: str
    extensions: tuple[str, ...]
    source_formats: tuple[str, ...]
    """``format_name`` values of the sources that read this format back."""
    render: Renderer
    flat: bool = False
    """Keys are one flat string (``PREFIX_A__B``) rather than a nested mapping."""
    dotted_fallback: bool = False
    """Without a source that reads this format, flat keys are dotted field paths (``db.host``), not upper-case."""


def format_for(filename: str) -> Format | None:
    """Pick the writer for an output file name.

    ``.env``-style names (``.env``, ``.env.local``) have no useful suffix, so the
    file name is checked as well.
    """
    if filename == ".env":
        return FORMATS[0]
    suffix = Path(filename).suffix.lower()
    for fmt in FORMATS:
        if suffix in fmt.extensions:
            return fmt
    # ``.env.local``, ``.env.production``: the suffix names an environment, not a format.
    # Checked last so that ``.env.json`` is still JSON.
    if filename.startswith(".env."):
        return FORMATS[0]
    return None


def supported_formats() -> str:
    """Human-readable list of supported extensions, for error messages."""
    return ", ".join(ext for fmt in FORMATS for ext in fmt.extensions)


def _value_of(node: Leaf | Required) -> Any:  # noqa: ANN401
    """A leaf's value, or ``None`` for a field without a default."""
    return None if isinstance(node, Required) else node.value


def is_required(node: Node) -> bool:
    """Whether the field has no default — also after a user filled its value in."""
    return isinstance(node, Required) or (isinstance(node, Leaf) and node.required)


def _plain(section: Section) -> dict[str, Any]:
    """The document as plain mappings; a ``Required`` field becomes ``None``."""
    result: dict[str, Any] = {}
    for key, node in section.children.items():
        result[key] = _plain(node) if isinstance(node, Section) else _value_of(node)
    return result


def _notes(section: Section, path: tuple[str, ...] = ()) -> dict[tuple[str, ...], list[str]]:
    """Comment payloads by the key path they describe — without any prefix.

    A key carries its ``field(doc=...)`` description and, when it has no default,
    a ``required: <type>`` marker.
    """
    notes: dict[tuple[str, ...], list[str]] = {}
    for key, node in section.children.items():
        texts = [node.doc] if node.doc else []
        if is_required(node) and not isinstance(node, Section):
            texts.append(f"required: {node.type_repr}")
        if texts:
            notes[(*path, key)] = texts
        if isinstance(node, Section):
            notes.update(_notes(node, (*path, key)))
    return notes


def _header(header: list[str], comment: str) -> list[str]:
    if not header:
        return []
    return [f"{comment} {line}" for line in header]


def _text_value(value: Any) -> str:  # noqa: ANN401
    """Render a value the way ``EnvFileSource``/``IniSource`` read it back."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _env_quoted(text: str) -> str:
    """Wrap *text* in quotes when the env reader would otherwise alter it.

    ``EnvFileSource`` strips whitespace around a value and then removes one pair of
    matching outer quotes, without any escaping. Whitespace at the edges, or quotes
    that are part of the value, would be lost — so the value gets its own pair,
    which the reader removes again and which keeps everything inside intact.
    """
    wrapped_in_quotes = len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'"  # noqa: PLR2004
    if text != text.strip() or wrapped_in_quotes:
        return f'"{text}"'
    return text


def render_env(section: Section, *, header: list[str]) -> str:
    """Write a flat ``KEY=value`` file.

    Keys are final by now: :func:`~dature.generation.naming.apply_naming` has
    already applied ``prefix`` and ``nested_sep``.
    """
    notes = _notes(section)
    lines = _header(header, "#")

    for key, node in section.children.items():
        if isinstance(node, Section):  # a flat document has no sections
            continue
        if lines and lines[-1] != "":
            lines.append("")
        lines.extend(f"# {note}" for note in notes.get((key,), ()))
        # A newline would split the value over two lines of the file: write it as ``\n``.
        text = _text_value(_value_of(node)).replace("\r", "\\r").replace("\n", "\\n")
        lines.append(f"{key}={_env_quoted(text)}")

    return "\n".join(lines) + "\n"


def render_json(section: Section, *, header: list[str]) -> str:  # noqa: ARG001 — JSON has no comments
    """Write a JSON file; a required field becomes ``null``.

    JSON has no timestamp type either, so a native ``datetime``/``date``/``time``
    is written as its string form — which is what the JSON sources parse back.
    ``inf`` and ``nan`` are not JSON numbers either, so they are written as strings.
    """
    return json.dumps(_finite(_plain(section)), indent=2, ensure_ascii=False, default=str) + "\n"


def _finite(value: Any) -> Any:  # noqa: ANN401
    """Replace ``inf``/``nan`` floats with their string form; ``json`` would emit ``Infinity``."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value


def render_json5(section: Section, *, header: list[str]) -> str:
    """Write a JSON5 file with comments, using ``json-five``'s own model round-trip.

    Comments are authored into the text and then parsed back through
    ``ModelLoader``/``ModelDumper``, so indentation is normalized by the library
    instead of by hand.
    """
    require_dep("json5", "json5")
    import json5  # noqa: PLC0415
    from json5.dumper import ModelDumper  # noqa: PLC0415
    from json5.loader import ModelLoader  # noqa: PLC0415

    text = _json5_text(_plain(section), _notes(section), header=header, indent=0)
    model = json5.loads(text, loader=ModelLoader())
    # ``json-five`` ships ``ModelDumper`` as a duck-typed sibling of ``BaseDumper`` rather
    # than a subclass, so the stubs reject it even though the round-trip is exactly what
    # the library documents.
    return str(json5.dumps(model, dumper=ModelDumper()))  # type: ignore[arg-type]


def _json5_text(
    document: dict[str, Any],
    notes: dict[tuple[str, ...], list[str]],
    path: tuple[str, ...] = (),
    *,
    header: list[str],
    indent: int,
) -> str:
    pad = "  " * indent
    inner_pad = "  " * (indent + 1)
    lines: list[str] = ["{"]
    lines.extend(f"{inner_pad}{line}" for line in _header(header, "//"))

    for key, value in document.items():
        lines.extend(f"{inner_pad}// {note}" for note in notes.get((*path, key), ()))
        if isinstance(value, dict):
            nested = _json5_text(value, notes, (*path, key), header=[], indent=indent + 1)
            lines.append(f"{inner_pad}{json.dumps(key)}: {nested},")
            continue
        lines.append(f"{inner_pad}{json.dumps(key)}: {json.dumps(value, ensure_ascii=False, default=str)},")

    lines.append(f"{pad}}}")
    return "\n".join(lines)


def render_yaml(section: Section, *, header: list[str]) -> str:
    """Write a YAML file with per-key comments via ``ruamel.yaml``."""
    require_dep("ruamel.yaml", "yaml")
    from ruamel.yaml import YAML  # noqa: PLC0415
    from ruamel.yaml.comments import CommentedMap  # noqa: PLC0415

    yaml = YAML()
    yaml.default_flow_style = False

    document = _commented(_plain(section), _notes(section), CommentedMap)
    if header:
        document.yaml_set_start_comment("\n".join(header))

    stream = StringIO()
    yaml.dump(document, stream)
    return stream.getvalue()


def _commented(
    value: Any,  # noqa: ANN401
    notes: dict[tuple[str, ...], list[str]],
    commented_map: Any,  # noqa: ANN401
    path: tuple[str, ...] = (),
) -> Any:  # noqa: ANN401
    """Build ruamel's comment-carrying mapping — the only shape it writes comments from."""
    if isinstance(value, (list, tuple)):
        return [_commented(item, notes, commented_map, path) for item in value]
    if not isinstance(value, dict):
        # ruamel writes ``datetime``/``date`` as timestamps but has no representer for ``time``.
        return value.isoformat() if isinstance(value, time) else value

    result = commented_map()
    for key, child in value.items():
        result[key] = _commented(child, notes, commented_map, (*path, key))
        # ruamel prefixes the comment with ``#`` itself, so the text must not carry one.
        # ``indent`` is in spaces: a key one level down starts at column 2 and its
        # comment sits one level further in, so the comment must follow the key's depth
        # rather than be pinned to the document root.
        if texts := notes.get((*path, key)):
            result.yaml_set_comment_before_after_key(key, before="\n".join(texts), indent=2 * len(path))
    return result


def render_toml(section: Section, *, header: list[str]) -> str:
    """Write a TOML file; ``None`` becomes an empty string (how ``TomlSource`` reads it)."""
    require_dep("toml_rs", "toml")
    import toml_rs  # noqa: PLC0415

    document = _toml_value(_plain(section))
    return _annotate(toml_rs.dumps(document), _notes(section), "#", header, multiline_strings=True)


def _toml_value(value: Any) -> Any:  # noqa: ANN401
    """TOML has no null: a missing value becomes the empty string, which ``TomlSource`` reads back."""
    if isinstance(value, dict):
        return {key: _toml_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_toml_value(item) for item in value]
    return "" if value is None else value


def render_ini(section: Section, *, header: list[str]) -> str:
    """Write an INI file: scalars live in a section, so a prefix (or nesting) is required."""
    if any(not isinstance(node, Section) for node in section.children.values()):
        msg = (
            "INI cannot express root-level keys: IniSource reads options only from sections. "
            "Add prefix= to the IniSource so the generated file is nested under a section."
        )
        raise ValueError(msg)

    parser = ConfigParser(interpolation=None)
    parser.optionxform = _keep_case  # type: ignore[method-assign, assignment]
    for name, values in _ini_sections(section).items():
        parser[name] = values

    stream = StringIO()
    parser.write(stream)
    return _annotate(stream.getvalue(), _notes(section), ";", header)


def _keep_case(option: str) -> str:
    """Replace ``ConfigParser``'s lowercasing: ``IniSource`` reads a key verbatim."""
    return option


def _ini_sections(section: Section) -> dict[str, dict[str, str]]:
    """Flatten the document into ``{section name: {key: text}}``, joining nested keys with ``.``.

    ``IniSource`` only ever reads options out of sections, so a scalar sitting at
    the document root cannot be represented.
    """
    sections: dict[str, dict[str, str]] = {}

    def walk(node: Section, path: tuple[str, ...]) -> None:
        scalars = {
            key: _text_value(_value_of(child)) for key, child in node.children.items() if not isinstance(child, Section)
        }
        if scalars:
            sections[".".join(path)] = scalars
        for key, child in node.children.items():
            if isinstance(child, Section):
                walk(child, (*path, key))

    walk(section, ())
    return sections


_SEGMENT = re.compile(r'"(?:[^"\\]|\\.)*"|[^.]+')


_MULTILINE_OPENERS: Final[tuple[str, ...]] = ('"""', "'''")


def _multiline_opener(line: str) -> str | None:
    """The TOML multi-line string delimiter a ``key = value`` line opens without closing, if any."""
    value = line.split(" = ", 1)[1].lstrip()
    for opener in _MULTILINE_OPENERS:
        if value.startswith(opener) and opener not in value[len(opener) :]:
            return opener
    return None


def _annotate(
    text: str,
    notes: dict[tuple[str, ...], list[str]],
    prefix: str,
    header: list[str],
    *,
    multiline_strings: bool = False,
) -> str:
    """Insert the comment lines a line-oriented writer could not emit.

    Neither ``toml_rs`` nor ``configparser`` writes comments, but both produce the
    same grammar — ``[table]`` headers and ``key = value`` lines — so one pass
    restores what :func:`_plain` dropped, placing each note before its key.

    With *multiline_strings* (TOML), the lines inside a ``\"\"\"`` string are copied
    as they are: a line of the value that looks like ``[table]`` or ``key = value``
    is not part of the document's structure.
    """
    lines = _header(header, prefix)
    if lines:
        lines.append("")

    path: tuple[str, ...] = ()
    closing: str | None = None
    for line in text.splitlines():
        if closing is not None:
            lines.append(line)
            if closing in line:
                closing = None
            continue
        if line.startswith("["):
            title = line.strip()
            title = title[2:-2] if title.startswith("[[") else title[1:-1]  # ``[[a.b]]`` is an array of tables
            path = tuple(_unquote(part) for part in _SEGMENT.findall(title))
            lines.extend(f"{prefix} {note}" for note in notes.get(path, ()))
        elif " = " in line:
            key = _unquote(line.split(" = ", 1)[0])
            lines.extend(f"{prefix} {note}" for note in notes.get((*path, key), ()))
            if multiline_strings:
                closing = _multiline_opener(line)
        lines.append(line)

    return "\n".join(lines).rstrip("\n") + "\n"


def _unquote(key: str) -> str:
    return json.loads(key) if key.startswith('"') else key


MARKDOWN_COLUMNS: Final[tuple[str, ...]] = ("Key", "Type", "Required", "Default", "Description")


def _md_cell(text: str) -> str:
    """Make *text* safe for one table cell: a pipe would end it, a newline would end the row."""
    return " ".join(text.split()).replace("|", "\\|")


def _md_rows(section: Section, path: tuple[str, ...] = ()) -> list[tuple[str, Leaf | Required]]:
    """Every field as ``(key, node)``; a nested section is flattened with ``.``."""
    rows: list[tuple[str, Leaf | Required]] = []
    for key, node in section.children.items():
        if isinstance(node, Section):
            rows.extend(_md_rows(node, (*path, key)))
        else:
            rows.append((".".join((*path, key)), node))
    return rows


def render_markdown(section: Section, *, header: list[str]) -> str:
    """Write a Markdown table of every key: name, type, whether it is required, default and description.

    The header goes into an HTML comment, the only comment Markdown has. A field
    without a default has an empty ``Default`` cell.
    """
    lines = _header(header, "<!--")
    lines = [f"{line} -->" for line in lines]
    if lines:
        lines.append("")

    lines.append("| " + " | ".join(MARKDOWN_COLUMNS) + " |")
    lines.append("|" + "|".join("---" for _ in MARKDOWN_COLUMNS) + "|")
    for key, node in _md_rows(section):
        default = "" if isinstance(node, Required) else _text_value(_value_of(node))
        cells = (
            key,
            node.type_repr,
            "yes" if is_required(node) else "no",
            default,
            node.doc or "",
        )
        lines.append("| " + " | ".join(_md_cell(cell) for cell in cells) + " |")

    return "\n".join(lines) + "\n"


FORMATS: Final[tuple[Format, ...]] = (
    Format("env", (".env", ".envfile"), ("env", "envfile"), render_env, flat=True),
    Format("json", (".json",), ("json",), render_json),
    Format("json5", (".json5",), ("json5",), render_json5),
    Format("yaml", (".yaml", ".yml"), ("yaml1.1", "yaml1.2"), render_yaml),
    Format("toml", (".toml",), ("toml1.0", "toml1.1"), render_toml),
    Format("ini", (".ini", ".cfg"), ("ini",), render_ini),
    Format("markdown", (".md", ".markdown"), ("env", "envfile"), render_markdown, flat=True, dotted_fallback=True),
)
