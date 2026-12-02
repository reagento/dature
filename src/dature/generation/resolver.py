"""Resolve the subset of expressions a source's naming options are written as.

Nothing here executes a source: values are read from literals, ``F[X].a.b``
paths, ``Absolute("…")`` and names that resolve to objects in the module's
namespace. Everything else is reported to the caller as unresolvable.
"""

import ast
from typing import Any

from dature.field_path import Absolute, FieldPath

MISSING = object()
"""Marker for "this name is not in the module's namespace"."""


def module_qualname(node: ast.expr) -> str | None:
    """Render a dotted name (``a.b.c``) back to a string, or ``None`` for anything else."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        inner = module_qualname(node.value)
        return f"{inner}.{node.attr}" if inner else None
    return None


class Resolver:
    """Resolve the subset of expressions the naming options may be written as."""

    def __init__(self, module: Any, *, filename: str) -> None:  # noqa: ANN401 — a module or ``None``
        self.module = module
        self.filename = filename
        self.warnings: list[str] = []

    def warn(self, node: ast.AST, message: str) -> None:
        """Record a ``file:line: message`` warning."""
        self.warnings.append(f"{self.filename}:{getattr(node, 'lineno', '?')}: {message}")

    def lookup(self, qualname: str) -> Any:  # noqa: ANN401
        """Resolve ``a.b.c`` against the module's namespace."""
        if self.module is None:
            return MISSING

        current: Any = self.module
        for part in qualname.split("."):
            if not hasattr(current, part):
                return MISSING
            current = getattr(current, part)
        return current

    def evaluate(self, node: ast.expr) -> tuple[bool, Any]:
        """Return ``(ok, value)`` for *node*; ``ok`` is ``False`` when it can't be resolved."""
        if isinstance(node, ast.Constant):
            return True, node.value
        if isinstance(node, ast.Subscript):
            return self._field_path(node, "subscript")
        if isinstance(node, ast.Attribute):
            return self._evaluate_attribute(node)
        if isinstance(node, ast.Name):
            return self._evaluate_name(node)
        if isinstance(node, ast.Dict):
            return self._evaluate_dict(node)
        if isinstance(node, (ast.List, ast.Tuple)):
            return self._evaluate_sequence(node)
        if isinstance(node, ast.Call):
            return self._evaluate_call(node)
        return self._unresolved(node, type(node).__name__)

    def _evaluate_name(self, node: ast.Name) -> tuple[bool, Any]:
        if self.module is not None and hasattr(self.module, node.id):
            return True, getattr(self.module, node.id)
        return self._unresolved(node, node.id)

    def _evaluate_attribute(self, node: ast.Attribute) -> tuple[bool, Any]:
        if self._is_field_path(node):
            return self._field_path(node, "attribute chain")

        qualname = module_qualname(node)
        if qualname is None:
            return False, None
        value = self.lookup(qualname)
        if value is MISSING:
            return self._unresolved(node, qualname)
        return True, value

    @staticmethod
    def _is_field_path(node: ast.expr) -> bool:
        """Whether *node* is an attribute chain rooted at an ``F[...]`` subscript."""
        current = node
        while isinstance(current, ast.Attribute):
            current = current.value
        if not isinstance(current, ast.Subscript):
            return False
        factory = module_qualname(current.value)
        return factory is not None and factory.rsplit(".", 1)[-1] == "F"

    def _field_path(self, node: ast.expr, fallback: str) -> tuple[bool, Any]:
        """Resolve ``F[Schema]`` / ``F[Schema].a.b`` into a real :class:`FieldPath`.

        ``F[Schema].a.b`` is an ``Attribute`` chain rooted at a ``Subscript``, so it
        cannot be resolved by walking the module namespace like a plain dotted name.
        """
        parts: list[str] = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.insert(0, current.attr)
            current = current.value

        if not isinstance(current, ast.Subscript):
            return self._unresolved(node, fallback)

        factory = module_qualname(current.value)
        if factory is None or factory.rsplit(".", 1)[-1] != "F":
            return self._unresolved(node, fallback)

        ok, owner = self.evaluate(current.slice)
        if not ok:
            return False, None
        return True, FieldPath(owner=owner, parts=tuple(parts))

    def _evaluate_dict(self, node: ast.Dict) -> tuple[bool, Any]:
        items: dict[Any, Any] = {}
        for key_node, value_node in zip(node.keys, node.values, strict=True):
            if key_node is None:
                return self._unresolved(node, "dict unpacking")
            key_ok, key = self.evaluate(key_node)
            value_ok, value = self.evaluate(value_node)
            if not (key_ok and value_ok):
                return False, None
            items[key] = value
        return True, items

    def _evaluate_sequence(self, node: ast.List | ast.Tuple) -> tuple[bool, Any]:
        values = []
        for element in node.elts:
            ok, value = self.evaluate(element)
            if not ok:
                return False, None
            values.append(value)
        return True, (tuple(values) if isinstance(node, ast.Tuple) else values)

    def _evaluate_call(self, node: ast.Call) -> tuple[bool, Any]:
        func = module_qualname(node.func)
        if func is None or self.module is None:
            return self._unresolved(node, "call")

        resolved = self.lookup(func)
        if resolved is Absolute and node.args:
            ok, value = self.evaluate(node.args[0])
            return (True, Absolute(value)) if ok else (False, None)

        return self._unresolved(node, f"call to {func}")

    def _unresolved(self, node: ast.AST, description: str) -> tuple[bool, Any]:
        self.warn(node, f"cannot resolve {description} statically — ignoring it")
        return False, None
