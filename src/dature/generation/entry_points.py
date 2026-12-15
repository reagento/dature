"""Recognise the dature entry points through which a project loads a schema.

The callee is resolved against the module's own namespace rather than matched by
the name it is written as, so a project's own helper called ``load`` — or a
third-party ``json.load`` — is not mistaken for dature.
"""

import ast

from dature.generation.resolver import MISSING, Resolver, module_qualname
from dature.instance import Dature
from dature.loading.loader import Loader
from dature.main import load as dature_load

_DATURE_METHODS = ("load", "loader")


def is_load_entry(func: ast.expr, resolver: Resolver) -> bool:
    """Whether *func* names one of dature's load entry points.

    ``load`` / ``dature.load`` and any alias of it, ``Loader(...)``,
    ``Loader.as_decorator(...)`` and the ``load``/``loader`` methods of a
    :class:`Dature` instance all qualify. A receiver that cannot be resolved —
    a ``conf`` created inside the function being scanned — is accepted on the
    method name alone: ``schema=`` already narrows such a call, and refusing it
    would lose real loads that only a scope analysis could confirm.
    """
    qualname = module_qualname(func)
    if qualname is None:
        return False

    resolved = resolver.lookup(qualname)
    if resolved is dature_load or resolved is Loader or resolved is Loader.as_decorator:
        return True

    receiver_name, _, method = qualname.rpartition(".")
    if not receiver_name:
        return False

    receiver = resolver.lookup(receiver_name)
    if isinstance(receiver, Loader):
        return method == "as_decorator"
    if isinstance(receiver, Dature):
        return method in _DATURE_METHODS
    return receiver is MISSING and method in _DATURE_METHODS


def is_function_load(node: ast.Call, resolver: Resolver) -> bool:
    """Whether *node* is a ``load(...)``-style call carrying ``schema=``."""
    if not any(keyword.arg == "schema" for keyword in node.keywords):
        return False
    return is_load_entry(node.func, resolver)


def is_decorator_load(node: ast.expr, resolver: Resolver) -> bool:
    """Whether *node* is a ``@load(...)`` / ``@dature.load(...)`` decorator call.

    There is no ``schema=`` here — the decorated class *is* the schema — so the
    callee alone has to identify dature.
    """
    if not isinstance(node, ast.Call) or any(keyword.arg == "schema" for keyword in node.keywords):
        return False
    return is_load_entry(node.func, resolver)
