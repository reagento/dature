"""Schema → tree of values to write into a generated config file.

Builds a JSON-like tree from a dataclass schema, mirroring what
``dature.load`` would accept: field defaults where present, a
:class:`Required` marker where a field has no default, and the nested shape of
every nested dataclass.

Field descriptions come from ``dataclasses.field(doc=...)`` (PEP 727).  The
attribute exists from Python 3.14; on older versions it is simply absent, so descriptions
are read through :func:`getattr` and a schema without any yields no comments.

Each value is serialized by adaptix, with :data:`~dature.providers.recipe.DEFAULT_DUMPERS`
added to the recipe — the mirror of the loaders dature installs, kept next to them so a
type dature learns to read is given its write form in the same place.

Keys are produced by the *naming* layer, which is why this module deals in
:class:`Leaf`/:class:`Section`/:class:`Required` nodes rather than plain dicts:
a leaf needs to carry its description and whether it is required, and a section
must remember which dataclass it mirrors, so aliases declared for a nested owner
can be applied after the rename.
"""

import types
from collections.abc import Callable
from dataclasses import MISSING, Field, dataclass, field, fields, is_dataclass
from datetime import date, datetime, time
from typing import Annotated, Any, Union, get_args, get_origin, get_type_hints

from adaptix import ProviderNotFoundError, Retort

from dature.protocols import DataclassInstance
from dature.providers.recipe import DEFAULT_DUMPERS


@dataclass(frozen=True, slots=True)
class Leaf:
    """A scalar value destined for one key in the output file."""

    value: Any
    type_repr: str
    doc: str | None = None
    required: bool = False
    """The field has no default; the value was filled in by the user (kept when merging into an existing file)."""


@dataclass(frozen=True, slots=True)
class Required:
    """A field with no default: the generated file holds a placeholder for it."""

    type_repr: str
    doc: str | None = None


@dataclass(frozen=True, slots=True)
class Section:
    """A nested mapping of keys."""

    children: dict[str, "Node"]
    doc: str | None = None
    schema: type | None = field(default=None, compare=False)
    """Dataclass this section mirrors, so the naming layer knows the owner of its fields."""


type Node = Leaf | Required | Section


def _strip_annotated(annotation: Any) -> Any:  # noqa: ANN401
    while get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]
    return annotation


def _optional_inner(annotation: Any) -> Any:  # noqa: ANN401
    """Return the single non-``None`` arm of an optional annotation, else *annotation*."""
    stripped = _strip_annotated(annotation)
    if get_origin(stripped) is Union or isinstance(stripped, types.UnionType):
        non_none = [arg for arg in get_args(stripped) if arg is not type(None)]
        if len(non_none) == 1:
            return _strip_annotated(non_none[0])
    return stripped


def type_repr(annotation: Any) -> str:  # noqa: ANN401
    """Render an annotation for a ``required: <type>`` comment."""
    annotation = _strip_annotated(annotation)
    if isinstance(annotation, type):
        return annotation.__name__
    return str(annotation).replace("typing.", "")


def field_doc(f: Field[Any]) -> str | None:
    """Return ``field(doc=...)`` collapsed to one line, or ``None``.

    ``Field.doc`` exists from Python 3.14 — on older versions the attribute is missing and
    descriptions are simply not available.
    """
    doc = getattr(f, "doc", None)
    if not doc:
        return None
    return " ".join(str(doc).split())


def _dump(retort: Retort, value: Any, annotation: Any) -> Any:  # noqa: ANN401
    """Write *value* in the form dature's loader for its type reads back.

    adaptix picks the dumper by the field's annotation — resolved through the
    same retort that a load uses — so ``Base64UrlStr`` and plain ``str``, one
    class at runtime, are told apart. Dates are the exception: YAML and TOML
    read a timestamp back as one, so the value is left for the format's writer
    to render. A value whose type has no dumper stays as it is too: dature has
    no loader for it either, so there is no form to match.
    """
    if isinstance(value, (datetime, date, time)):
        return value
    target = type(value) if annotation is Any else annotation
    try:
        return retort.dump(value, target)
    except ProviderNotFoundError:
        return value


def _node_for_value(value: Any, annotation: Any, *, doc: str | None, retort: Retort) -> Node:  # noqa: ANN401
    """Describe a field value.

    A nested dataclass instance becomes a :class:`Section` built from its own
    field values, so ``db: Db = field(default_factory=Db)`` yields the nested
    keys with ``Db``'s defaults rather than an opaque blob.
    """
    if is_dataclass(value) and not isinstance(value, type):
        return _build_section(type(value), instance=value, doc=doc, retort=retort)
    return Leaf(value=_dump(retort, value, annotation), type_repr=type_repr(annotation), doc=doc)


def _default_of(f: Field[Any]) -> tuple[bool, Any]:
    """Return ``(has_default, value)`` for *f*."""
    if f.default is not MISSING:
        return True, f.default
    if f.default_factory is not MISSING:
        return True, f.default_factory()
    return False, None


def _build_section(
    schema: type[DataclassInstance],
    *,
    retort: Retort,
    instance: Any = MISSING,  # noqa: ANN401
    seen: frozenset[type] = frozenset(),
    doc: str | None = None,
) -> Section:
    """Build the section describing *schema*'s fields.

    *instance*, when given, is a live dataclass whose attribute values are used
    as the defaults — this is how a ``field(default_factory=Db)`` default keeps
    whatever the instance actually holds instead of a bare ``Db()``.
    *seen* guards against self-referential schemas.
    """
    try:
        hints = get_type_hints(schema, include_extras=True)
    except (NameError, TypeError, AttributeError):
        hints = {}

    children: dict[str, Node] = {}
    for f in fields(schema):
        if not f.init:
            continue
        annotation = hints.get(f.name, Any)
        child_doc = field_doc(f)
        try:
            has_value, value = (True, getattr(instance, f.name)) if instance is not MISSING else _default_of(f)
            if has_value:
                children[f.name] = _node_for_value(value, annotation, doc=child_doc, retort=retort)
                continue
        except Exception as exc:
            # A default_factory may read the environment or a file, and a dumper may reject
            # a value: either way the user needs to know which field it was.
            msg = f"{schema.__name__}.{f.name}: cannot build the default value ({type(exc).__name__}: {exc})"
            raise ValueError(msg) from exc

        nested = _optional_inner(annotation)
        if is_dataclass(nested) and isinstance(nested, type):
            children[f.name] = (
                Required(type_repr(annotation), child_doc)
                if nested in seen
                else _build_section(nested, retort=retort, seen=seen | {schema}, doc=child_doc)
            )
            continue

        children[f.name] = Required(type_repr(annotation), child_doc)

    return Section(children=children, doc=doc, schema=schema)


def build_tree(schema: type[DataclassInstance]) -> Section:
    """Return the unkeyed tree of values for *schema*."""
    retort = Retort(recipe=DEFAULT_DUMPERS)
    return _build_section(schema, retort=retort, seen=frozenset({schema}))


def merge_trees(trees: list[tuple[Section, str]], *, on_conflict: Callable[[str, str, str], None]) -> Section:
    """Merge per-schema trees into one document.

    Keys are not yet flattened, so merging happens after naming.  Two sections
    under the same key (schemas sharing a ``prefix``) are merged key by key, so
    neither loses its fields.  *on_conflict* is called with
    ``(dotted key, first_origin, second_origin)`` when the same leaf arrives with
    different values; the second tree wins, matching the ``last_wins`` default.
    """
    result: dict[str, Node] = {}
    origins: dict[str, str] = {}

    for tree, origin in trees:
        _merge_into(result, origins, tree.children, origin, (), on_conflict)

    return Section(children=result)


def _origin_of(origins: dict[str, str], path: tuple[str, ...]) -> str:
    """Origin recorded for *path* or for its nearest recorded ancestor."""
    for length in range(len(path), 0, -1):
        if (origin := origins.get(".".join(path[:length]))) is not None:
            return origin
    return ""


def _merge_into(
    target: dict[str, Node],
    origins: dict[str, str],
    incoming: dict[str, Node],
    origin: str,
    path: tuple[str, ...],
    on_conflict: Callable[[str, str, str], None],
) -> None:
    for key, node in incoming.items():
        key_path = (*path, key)
        previous = target.get(key)
        if previous is None:
            target[key] = node
            origins[".".join(key_path)] = origin
        elif isinstance(previous, Section) and isinstance(node, Section):
            merged = dict(previous.children)
            _merge_into(merged, origins, node.children, origin, key_path, on_conflict)
            target[key] = Section(children=merged, doc=node.doc or previous.doc)
        elif previous != node:
            on_conflict(".".join(key_path), _origin_of(origins, key_path), origin)
            target[key] = node
            origins[".".join(key_path)] = origin
