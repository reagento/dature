"""Import a project module so the objects it defines can be introspected.

Imports are not cached in a module-level dictionary: the interpreter's own
``sys.modules`` already is that cache. Reusing it also covers a case a private
cache misses — a file that another module already imported as ``import settings``
must not be executed again, because the second copy would define a second
``Settings`` class that no longer matches the first.
"""

import ast
import importlib.util
import sys
from dataclasses import dataclass
from importlib.abc import Loader as ModuleLoader
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType

from dature.generation.entry_points import is_load_entry
from dature.generation.resolver import Resolver


@dataclass(frozen=True, slots=True)
class ImportedModule:
    """A module file together with the module object it was imported into."""

    path: Path
    module: ModuleType | None
    label: str | None = None
    """How the module was named on the command line; shown in the file header. Defaults to *path*."""
    error: str | None = None
    """Why the import failed and could not be recovered, if it did. The module is then only partly defined."""


def import_module_for(path: Path, *, module_name: str | None = None) -> ModuleType | None:
    """Import *path* and return the module; see :func:`import_module_reporting` for the failure reason."""
    return import_module_reporting(path, module_name=module_name)[0]


def import_module_reporting(path: Path, *, module_name: str | None = None) -> tuple[ModuleType | None, str | None]:
    """Import the module stored in *path*, so its objects can be introspected.

    Returns ``(module, error)``. *error* is ``None`` unless the module raised on
    import and no retry could recover it — the module then holds only the names
    defined before the failure, and the caller should say so rather than report
    "no schema found".

    *module_name* is the dotted name the caller already has (``--schema
    pkg.mod:Foo``); the module is then imported under that name, so package
    relative imports resolve the way they do in the project itself. Without a name
    — a file found by scanning ``--path`` — the module is executed under the name
    it is importable by, or its own file stem, with the file's directory on
    ``sys.path``. Nothing is assumed about ``__init__.py`` in the ancestors: a
    namespace package and a plain project directory do not have one.

    Importing runs the module's top-level code, which for a config module means
    actually loading it — ``@load(...)`` at module level will fail when the
    config file does not exist yet. That is the normal case for a project that
    is *about* to get its first config file, so a raising module is retried with
    every load neutralised (see :func:`_exec_without_loads`) instead of being fatal.
    """
    resolved = path.resolve()
    package = _package_of(resolved) if module_name is None else None
    names = _candidate_names(resolved, module_name)
    if package is not None and package[0] not in names:
        names.insert(0, package[0])

    already_imported = _from_sys_modules(names, resolved)
    if already_imported is not None:
        return already_imported, None

    spec = _packaged_spec(resolved, *package) if package is not None else None
    if spec is None:
        stem = _candidate_names(resolved, None)[0]
        exec_name = names[0] if module_name is not None else _free_name(stem, resolved)
        spec = _spec_for(resolved, exec_name, by_name=module_name is not None)
    if spec is None or spec.loader is None:
        return None, f"cannot build an import spec for {resolved}"
    return _exec_module(spec.name, resolved, spec, spec.loader)


def _package_of(path: Path) -> tuple[str, Path] | None:
    """Dotted name of *path* and the directory to import it from, if it sits in a package.

    The name comes from the chain of ``__init__.py`` directories above the file. A module
    inside a package must run under that name, or its relative imports
    (``from .models import X``) have no parent to resolve against.
    """
    parts = [] if path.name == "__init__.py" else [path.stem]
    directory = path.parent
    while (directory / "__init__.py").exists():
        parts.insert(0, directory.name)
        directory = directory.parent
    return (".".join(parts), directory) if len(parts) > 1 else None


def _packaged_spec(path: Path, name: str, root: Path) -> ModuleSpec | None:
    """Spec of *name* when it resolves to *path* itself, with *root* appended to ``sys.path``."""
    if str(root) not in sys.path:
        sys.path.append(str(root))
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError):
        return None
    if spec is None or spec.loader is None or spec.origin is None or Path(spec.origin).resolve() != path:
        return None
    return spec


def _free_name(name: str, path: Path) -> str:
    """Return a ``sys.modules`` key for *path* that no other module is using.

    A scanned file is named after its stem, which may be ``logging`` or ``types`` —
    or the stem of another scanned file. Registering it under that name would
    overwrite the stdlib module (or the sibling) for the rest of the process.
    """
    if name not in sys.modules and name not in sys.stdlib_module_names:
        return name
    return f"_dature_scan_{name}_{abs(hash(path)):x}"


def _candidate_names(path: Path, module_name: str | None) -> list[str]:
    """Names *path* may already be known by, most specific first."""
    if module_name is not None:
        return [module_name]

    names = [path.parent.name if path.name == "__init__.py" else path.stem]
    for entry in sys.path:
        if not entry:
            continue
        try:
            relative = path.relative_to(Path(entry).resolve())
        except ValueError:
            continue
        if not relative.name:  # the path is the sys.path entry itself, not a file below it
            continue
        parts = list(relative.with_suffix("").parts)
        if parts and parts[-1] == "__init__":
            parts.pop()
        if parts and (dotted := ".".join(parts)) not in names:
            names.append(dotted)
    return names


def _from_sys_modules(names: list[str], path: Path) -> ModuleType | None:
    """Return the module *path* was already imported into, if any."""
    for name in names:
        module = sys.modules.get(name)
        if module is None:
            continue
        origin = getattr(module, "__file__", None)
        if origin is not None and Path(origin).resolve() == path:
            return module
    return None


def _spec_for(path: Path, name: str, *, by_name: bool) -> ModuleSpec | None:
    """Build the module spec to execute *path* with, under *name*."""
    if by_name:
        try:
            spec = importlib.util.find_spec(name)
        except (ImportError, ValueError):
            spec = None
        if spec is not None and spec.loader is not None:
            return spec

    parent = str(path.parent)
    if parent not in sys.path:
        sys.path.append(parent)
    package_dirs = [parent] if path.name == "__init__.py" else None
    return importlib.util.spec_from_file_location(name, path, submodule_search_locations=package_dirs)


def _exec_module(name: str, path: Path, spec: ModuleSpec, loader: ModuleLoader) -> tuple[ModuleType, str | None]:
    """Execute *spec*, tolerating failures raised by module-level loads.

    A config module often runs ``load(...)`` at import time, and that call fails
    precisely when the config file this command is about to generate does not
    exist yet. Definitions that follow the failing statement would then be lost.
    Rather than give up, the module is executed a second time with every
    ``@load(...)`` decorator and every module-level ``load(...)`` call neutralised,
    so all dataclasses become available. The pristine result is preferred when it
    exists — only the failure path pays for the second pass.
    """
    # Executed through the loader rather than ``importlib.import_module`` on purpose:
    # a failed import is removed from ``sys.modules`` by CPython, while the module
    # object we already hold still carries every name defined before the failure.
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — retried below with loads neutralised
        return _exec_without_loads(name, path, spec, module, _describe(exc))
    return module, None


def _describe(exc: BaseException) -> str:
    """``ExcType: message`` for a warning."""
    return f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__


def _exec_without_loads(
    name: str, path: Path, spec: ModuleSpec, partial: ModuleType, error: str
) -> tuple[ModuleType, str | None]:
    """Execute *path* with every dature load made inert, keeping the dataclasses.

    Returns the module together with *error* when the retry could not help, and
    ``None`` as the error when it recovered the module.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, SyntaxError):
        return partial, error

    if not _neutralize_loads(tree, Resolver(partial, filename=str(path))):
        # Nothing in the module was a dature entry point: the failure came from
        # somewhere else, and executing the module one more time cannot help.
        return partial, error

    ast.fix_missing_locations(tree)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        exec(compile(tree, str(path), "exec"), module.__dict__)  # noqa: S102 — the user's own module
    except (Exception, SystemExit) as exc:  # noqa: BLE001 — nothing more to fall back to
        sys.modules[name] = partial
        return partial, _describe(exc)
    return module, None


def _neutralize_loads(tree: ast.Module, resolver: Resolver) -> bool:
    """Replace ``load(...)`` calls and ``@load(...)`` decorators with an identity stub.

    The decorated class must stay a plain dataclass, and a module-level
    ``CONFIG = load(...)`` must still bind *something* so later code that touches
    it does not raise ``NameError``. Returns whether anything was rewritten.
    """
    neutralizer = _LoadNeutralizer(resolver)
    neutralizer.visit(tree)
    return neutralizer.neutralized


class _LoadNeutralizer(ast.NodeTransformer):
    """Rewrite the dature loads of one module, and only those."""

    def __init__(self, resolver: Resolver) -> None:
        self.resolver = resolver
        self.neutralized = False

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        if is_load_entry(node.func, self.resolver):
            self.neutralized = True
            return ast.Constant(value=None)
        return node

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        # Drop the decorator before generic_visit, otherwise it is visited first
        # and rewritten into ``None`` — leaving ``@None`` on the class.
        kept = [decorator for decorator in node.decorator_list if not self._is_load_decorator(decorator)]
        if len(kept) != len(node.decorator_list):
            self.neutralized = True
        node.decorator_list = kept
        self.generic_visit(node)
        return node

    def _is_load_decorator(self, node: ast.expr) -> bool:
        return isinstance(node, ast.Call) and is_load_entry(node.func, self.resolver)
