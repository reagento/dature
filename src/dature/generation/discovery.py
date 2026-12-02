"""Find the dataclasses a project actually loads through dature.

Discovery is static: modules are imported only so the *objects* can be fetched
(``getattr(module, "Settings")``), while the question "which schema is loaded,
and with which source options" is answered from the module's AST. Nothing is
registered at import time and no class is modified, so the same scan works for
decorator mode, function mode and module-level ``Loader`` objects alike.

Loading a source just to read its ``prefix`` would be a side effect the user did
not ask for — it could open files or talk to a remote server — so source
arguments are resolved from their AST only: literals, ``F[X].a.b``,
``Absolute("…")``, dict/list/tuple, and names that resolve to module-level
objects.
"""

import ast
import fnmatch
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

from dature.generation.entry_points import is_decorator_load, is_function_load
from dature.generation.resolver import Resolver, module_qualname
from dature.loading.loader import Loader
from dature.protocols import DataclassInstance
from dature.sources.protocol import SourceProtocol
from dature.type_aliases import FieldMapping, NameStyle

DEFAULT_EXCLUDES = frozenset(
    {
        "__pycache__",
        ".venv",
        "venv",
        ".git",
        ".tox",
        ".mypy_cache",
        ".ruff_cache",
        "site-packages",
        "node_modules",
        "build",
        "dist",
        "*.egg-info",
    }
)
"""Directory names skipped when scanning ``--path`` unless the caller adds more."""

_NAMING_KWARGS = ("prefix", "name_style", "field_mapping", "nested_sep")


@dataclass(frozen=True, slots=True)
class SourceInfo:
    """A source as written in the project: its format and the naming options it was given."""

    format_name: str | None
    prefix: str | None = None
    name_style: NameStyle | None = None
    field_mapping: FieldMapping | None = None
    nested_sep: str = "__"


@dataclass(frozen=True, slots=True)
class Target:
    """One loaded schema plus the sources it is loaded from."""

    schema: type[DataclassInstance]
    sources: tuple[SourceInfo, ...]
    origin: str
    """``file:line`` or ``module:Name``, used in messages."""
    display_origin: str = ""
    """``origin`` with the module named as the user wrote it; used in the file header. Falls back to ``origin``."""


@dataclass(slots=True)
class DiscoveryResult:
    targets: list[Target] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def collect_python_files(root: Path, *, exclude: Iterable[str] = ()) -> list[Path]:
    """Return every module file under *root*, skipping virtualenvs, caches and *exclude*.

    *exclude* holds additional ``fnmatch`` patterns, matched against each
    directory name below *root* on top of :data:`DEFAULT_EXCLUDES`. Only the part
    below *root* is matched: a project that happens to live in a directory called
    ``venv`` is still scanned.
    """
    patterns = (*DEFAULT_EXCLUDES, *exclude)
    return [
        path
        for path in sorted(root.rglob("*.py"))
        if not any(fnmatch.fnmatch(part, pattern) for part in path.relative_to(root).parts[:-1] for pattern in patterns)
    ]


def _is_dataclass_type(value: object) -> bool:
    """Whether *value* is a dataclass class (not an instance)."""
    return isinstance(value, type) and hasattr(value, "__dataclass_fields__")


def _source_info_from_instance(source: SourceProtocol) -> SourceInfo:
    """Describe a source that already exists at module level."""
    return SourceInfo(
        format_name=source.format_name,
        prefix=source.prefix,
        name_style=source.name_style,
        field_mapping=source.field_mapping,
        nested_sep=getattr(source, "nested_sep", "__"),
    )


def _source_info(node: ast.expr, resolver: Resolver) -> SourceInfo | None:
    """Turn one positional argument of ``load(...)`` into a :class:`SourceInfo`."""
    if isinstance(node, ast.Call):
        return _call_source_info(node, resolver)

    if isinstance(node, ast.Name) and resolver.module is not None:
        instance = getattr(resolver.module, node.id, None)
        if isinstance(instance, SourceProtocol):
            return _source_info_from_instance(instance)

    resolver.warn(node, "source argument is not statically inspectable — its naming options are ignored")
    return None


def _call_source_info(node: ast.Call, resolver: Resolver) -> SourceInfo:
    """Read a source constructed inline: ``JsonSource(file=..., prefix=...)``."""
    kwargs = {kw.arg: kw.value for kw in node.keywords if kw.arg is not None}

    format_name: str | None = None
    if (func_name := module_qualname(node.func)) is not None:
        declared = getattr(resolver.lookup(func_name), "format_name", None)
        format_name = declared if isinstance(declared, str) else None

    info: dict[str, Any] = {}
    for name in _NAMING_KWARGS:
        if name not in kwargs:
            continue
        ok, value = resolver.evaluate(kwargs[name])
        if ok:
            info[name] = value
        else:
            resolver.warn(kwargs[name], f"could not resolve {name}= for this source — falling back to bare field names")

    return SourceInfo(
        format_name=format_name,
        prefix=info.get("prefix"),
        name_style=info.get("name_style"),
        field_mapping=info.get("field_mapping"),
        nested_sep=info.get("nested_sep", "__"),
    )


def _schema_from_call(node: ast.Call, resolver: Resolver) -> Any:  # noqa: ANN401
    for kw in node.keywords:
        if kw.arg == "schema":
            ok, value = resolver.evaluate(kw.value)
            return value if ok else None
    return None


def _sources(args: Iterable[ast.expr], resolver: Resolver) -> tuple[SourceInfo, ...]:
    """Describe the positional source arguments of one ``load(...)`` call."""
    return tuple(info for info in (_source_info(arg, resolver) for arg in args) if info is not None)


def _collect_decorated_class(
    node: ast.ClassDef, module: ModuleType | None, resolver: Resolver, result: DiscoveryResult, label: str
) -> None:
    """Record a class decorated with ``@load(...)`` as a loaded schema."""
    for decorator in node.decorator_list:
        if not is_decorator_load(decorator, resolver):
            continue
        assert isinstance(decorator, ast.Call)  # noqa: S101 — narrowed by is_decorator_load

        schema = getattr(module, node.name, None) if module is not None else None
        if not _is_dataclass_type(schema):
            return

        result.targets.append(
            Target(
                schema=schema,  # type: ignore[arg-type]
                sources=_sources(decorator.args, resolver),
                origin=f"{resolver.filename}:{node.lineno}",
                display_origin=f"{label}:{node.lineno}",
            )
        )
        return


def scan_module_object(obj: object, *, origin: str, display_origin: str = "") -> Target | None:
    """Build a :class:`Target` from a module-level ``Loader``.

    Only ``Loader`` reaches here: a bare dataclass at module level says nothing
    about *whether* it is loaded, which is exactly the question this command
    answers. Module-level sources are read from the AST instead, so that no
    file is opened and no remote client is constructed.
    """
    if not isinstance(obj, Loader):
        return None

    schema = getattr(obj, "_schema", None)
    if not _is_dataclass_type(schema):
        return None

    sources = tuple(_source_info_from_instance(source) for source in obj._sources)  # noqa: SLF001
    return Target(schema=schema, sources=sources, origin=origin, display_origin=display_origin)  # type: ignore[arg-type]


def scan_source(text: str, filename: str, module: ModuleType | None, label: str | None = None) -> DiscoveryResult:
    """Find every loaded schema in one module source.

    *label* names the module in the generated file's header; it defaults to *filename*.
    """
    label = label or filename
    result = DiscoveryResult()
    try:
        tree = ast.parse(text, filename=filename)
    except SyntaxError as exc:
        result.warnings.append(f"{filename}: could not parse ({exc.msg})")
        return result

    resolver = Resolver(module, filename=filename)

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            _collect_decorated_class(node, module, resolver, result, label)
            continue

        if not isinstance(node, ast.Call) or not is_function_load(node, resolver):
            continue

        schema = _schema_from_call(node, resolver)
        if not _is_dataclass_type(schema):
            continue

        result.targets.append(
            Target(
                schema=schema,
                sources=_sources(node.args, resolver),
                origin=f"{filename}:{node.lineno}",
                display_origin=f"{label}:{node.lineno}",
            )
        )

    result.warnings.extend(w for w in resolver.warnings if w not in result.warnings)
    return result
