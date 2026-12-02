"""Compiler plumbing shared by every model-loader provider dature adds to a recipe."""

import linecache
from contextvars import ContextVar
from dataclasses import is_dataclass
from typing import Any

from adaptix import CannotProvide, Loader, Mediator

from dature.providers._adaptix_compat import (
    BasicClosureCompiler,
    ClosureCompiler,
    LocatedRequest,
    ModelLoaderProvider,
)
from dature.type_aliases import ProbeDict

# Set by ``RetortCache.ephemeral_compilation`` while a load is in flight with ``cache_engine``
# off, i.e. when a fresh ``Retort`` is compiled on every call and nothing it generates outlives
# the call. ``False`` otherwise (``cache_engine=True`` compiles once per key and keeps it). Not
# prefixed with an underscore despite being adaptix-compiler plumbing: ``RetortCache`` (a
# different module) needs to set/reset it around each load. A ``ContextVar`` rather than a plain
# module-level flag: it's per-context (thread/async-task), so a concurrent load elsewhere keeps
# its own mode and this one is never touched by, or touches, that one.
ephemeral_compilation_var: ContextVar[bool] = ContextVar("_dature_ephemeral_compilation", default=False)


class _EphemeralAwareCompiler(BasicClosureCompiler):
    """``BasicClosureCompiler`` that leaves nothing in ``linecache`` for throwaway compilations.

    adaptix's ``_compile`` unconditionally writes the compiled source into the process-global
    ``linecache.cache`` (for traceback readability) and never evicts it — see
    ``adaptix._internal.code_tools.compiler.BasicClosureCompiler._compile`` and
    https://github.com/reagento/adaptix/issues/461. That is harmless when the compiled
    ``Retort`` is kept, but with ``cache_engine`` off a fresh one is compiled on every call, so
    the cache would grow without bound.

    Evicting the entries after the fact is not enough on its own: every call also gets a
    *unique* filename (adaptix's global counter), and inserting/removing unique keys keeps one
    new string alive per call under ``tracemalloc`` and periodically resizes the (process-wide,
    often huge) ``linecache.cache`` dict. So while ``ephemeral_compilation_var`` is set this
    compiler reuses a stable filename and drops the entry right after adaptix writes it. When
    it is unset the stock behaviour is kept, so compiled-once loaders keep readable tracebacks.

    This is a plain subclass used only by the providers below — nothing in adaptix itself is
    modified or patched, so code elsewhere in the process using adaptix directly is unaffected.
    """

    def _compile(self, source: str, unique_filename: str, namespace: dict[str, Any]) -> Any:  # noqa: ANN401
        result = super()._compile(source, unique_filename, namespace)
        if ephemeral_compilation_var.get():
            linecache.cache.pop(unique_filename, None)
        return result

    def _get_unique_id(self, base_id: str) -> str:
        if ephemeral_compilation_var.get():
            return base_id
        return super()._get_unique_id(base_id)


class _EphemeralAwareCompilerMixin:
    """Shared ``_get_compiler`` override for every ``ModelLoaderProvider`` subclass dature adds
    to a recipe, so ``_EphemeralAwareCompiler`` sees every model dature compiles, not just the
    built-in provider's.
    """

    def _get_compiler(self) -> ClosureCompiler:
        return _EphemeralAwareCompiler()


class TrackingModelLoaderProvider(_EphemeralAwareCompilerMixin, ModelLoaderProvider):  # type: ignore[no-untyped-call]
    """Drop-in replacement for adaptix's built-in ``ModelLoaderProvider``, ephemeral-aware.

    Placed in every recipe (``build_base_recipe``) so it shadows the built-in provider for
    ordinary (non-skip-field) models too — otherwise those would still compile through the
    stock ``BasicClosureCompiler`` and leak into ``linecache`` regardless of
    ``RetortCache.ephemeral_compilation``.

    Restricted to actual dataclasses via ``provide_loader``: adaptix's own ``ModelLoaderProvider``
    matches *any* location (``AnyLocStackChecker``) and only avoids misfiring on non-model types
    like ``ipaddress.IPv4Address``/``uuid.UUID`` because it sits, in the built-in recipe, *after*
    the dedicated providers for those types — first-match-wins. Since ``.extend()`` puts this
    provider *before* all of adaptix's built-ins (including those dedicated providers), it would
    otherwise shadow them too whenever generic shape resolution happens to succeed for such a
    type, producing a structurally-resolvable-but-wrong loader (e.g. expecting a mapping instead
    of a bare string). Explicitly declining anything that isn't a dataclass reproduces the
    built-in's effective scope without depending on recipe order.
    """

    def provide_loader(
        self,
        mediator: Mediator[Loader[ProbeDict]],
        request: LocatedRequest[Loader[ProbeDict]],
    ) -> Loader[ProbeDict]:
        loc_type = getattr(request.last_loc, "type", None)
        if not (isinstance(loc_type, type) and is_dataclass(loc_type)):
            raise CannotProvide
        return super().provide_loader(mediator, request)  # type: ignore[arg-type]
