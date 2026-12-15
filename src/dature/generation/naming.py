"""Schema field paths → keys of the generated document.

The rules here mirror what dature *reads*, so a generated file can be loaded
back by the same kind of source:

- file sources (json/yaml/toml/ini): a ``prefix`` nests the whole document, a
  ``name_style`` renames keys, and ``field_mapping`` substitutes aliases;
- env sources: keys are ``PREFIX + UPPER(SEGMENTS)`` joined with ``nested_sep``,
  so the tree is flattened into one level.

Aliases are resolved through :func:`build_alias_map` — the very function
``AliasProvider`` uses at load time — rather than reimplemented, so a generated
alias key is guaranteed to be one the loader recognizes. Only its same-level
entries matter: the loader maps a nested field's alias at the level of that
field, which is where the generator writes it. An :class:`Absolute` alias is
addressed by the field's full path from the schema root, the way a source
injects it at load time, so such keys are written beside the document root
rather than under the prefix.
"""

from dataclasses import dataclass

from dature.field_path import Absolute, FieldPath
from dature.generation.tree import Node, Section
from dature.providers.alias import AliasEntry, build_alias_map, entries_for_type
from dature.providers.name_layout import input_keys
from dature.type_aliases import FieldMapping, NameStyle


@dataclass(frozen=True, slots=True)
class NamingSpec:
    """How one source turns a schema field into a document key."""

    prefix: str | None = None
    name_style: NameStyle | None = None
    field_mapping: FieldMapping | None = None
    nested_sep: str = "__"
    flat: bool = False
    """``True`` for env-style sources: keys are one flat string, not a nested mapping."""
    uppercase: bool = True
    """Upper-case flat keys (env convention); ``False`` keeps the field names as they are."""


class _Renamer:
    """Name one value tree: the spec, the alias lookups it needs, and the keys found so far."""

    def __init__(self, spec: NamingSpec) -> None:
        self.spec = spec
        self.aliases = build_alias_map(spec.field_mapping or {})
        self.absolute = _absolute_aliases(spec.field_mapping)
        self.root_keys: dict[str, Node] = {}
        """Keys of Absolute aliases: they belong beside the document root, not under the prefix."""
        self.root_aliases: set[str] = set()
        """Top-level keys that came from an alias: an env source matches them verbatim, so they keep their case."""

    def rename(self, section: Section, path: tuple[str, ...] = ()) -> dict[str, Node]:
        """Return the children of *section* under their keys, recursing into nested schemas.

        *path* is the field path of *section* counted from the schema root, which
        is how an Absolute alias addresses its field.
        """
        if section.schema is None:
            return dict(section.children)

        keys = input_keys(section.schema, self.spec.name_style, self.spec.field_mapping)
        result: dict[str, Node] = {}
        for name, child in section.children.items():
            node: Node = child
            if isinstance(child, Section):
                node = Section(children=self.rename(child, (*path, name)), doc=child.doc, schema=child.schema)
            if alias := self.absolute.get((*path, name)):
                self.root_keys[alias] = node
                continue
            key, is_alias = self._key(section.schema, name, keys)
            if is_alias and not path:
                self.root_aliases.add(key)
            result[key] = node

        return result

    def _key(self, schema: type, field_name: str, keys: dict[str, str]) -> tuple[str, bool]:
        """Return the key *field_name* of *schema* is written under, and whether it is an alias."""
        for entry in entries_for_type(self.aliases, schema) or ():
            if isinstance(entry, AliasEntry) and entry.field_name == field_name:
                # AliasProvider matches aliases verbatim — name_style is not applied to them.
                return entry.aliases[0], True

        return keys.get(field_name, field_name), False


def apply_naming(section: Section, spec: NamingSpec) -> Section:
    """Rename every field of *section* according to *spec*.

    Each fragment of the tree carries the dataclass it mirrors, so a field is
    renamed in the context of its own owner: aliases are declared per owner
    type, not by the dotted path a field happens to sit at.
    """
    renamer = _Renamer(spec)
    children = renamer.rename(section)
    if spec.flat:
        children = _flatten(Section(children=children), spec, verbatim=renamer.root_aliases)
    elif spec.prefix:
        children = _nest_under(spec.prefix, children)

    return Section(children={**renamer.root_keys, **children}, doc=section.doc, schema=section.schema)


def _absolute_aliases(field_mapping: FieldMapping | None) -> dict[tuple[str, ...], str]:
    """Map the field path an Absolute alias addresses — counted from the schema root — to its key."""
    absolute: dict[tuple[str, ...], str] = {}
    for field_path, aliases in (field_mapping or {}).items():
        if not isinstance(field_path, FieldPath) or not field_path.parts:
            continue
        for alias in (aliases,) if isinstance(aliases, str) else aliases:
            if isinstance(alias, Absolute):
                absolute[field_path.parts] = str(alias)
                break

    return absolute


def _nest_under(prefix: str, children: dict[str, Node]) -> dict[str, Node]:
    """Wrap *children* into one section per part of the dotted *prefix*."""
    for part in reversed(prefix.split(".")):
        children = {part: Section(children=children)}
    return children


def _flatten(
    section: Section,
    spec: NamingSpec,
    path: tuple[str, ...] = (),
    *,
    verbatim: frozenset[str] | set[str] = frozenset(),
) -> dict[str, Node]:
    """Collapse the tree into ``{ENV_VAR_NAME: node}`` — the shape a flat source reads.

    A top-level key in *verbatim* is an alias: the env source matches it against the
    raw key, so upper-casing it would make it unreadable (``serverPort`` ≠ ``SERVERPORT``).
    """
    prefix = spec.prefix or ""
    result: dict[str, Node] = {}
    for key, child in section.children.items():
        if isinstance(child, Section):
            result.update(_flatten(child, spec, (*path, key)))
        elif not path and key in verbatim:
            result[prefix + key] = child
        else:
            name = spec.nested_sep.join((*path, key))
            result[prefix + (name.upper() if spec.uppercase else name)] = child

    return result
