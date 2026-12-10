"""Single-source and multi-source load orchestration.

``load_single`` handles one source; ``load_and_merge`` handles multiple sources.
Their documented single/multi asymmetry is intentional and visible here side-by-side:
single-source defers field-pass errors and merges them with root-retort errors (one
ExceptionGroup covers both validator and missing-field failures), while multi-source raises
per-source immediately so the caller knows exactly which source failed.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Never, cast

from adaptix import Retort

from dature.config import ErrorDisplayConfig, MaskingConfig
from dature.errors import DatureConfigError, FieldLoadError, SourceLoadError
from dature.errors.extraction import handle_load_errors
from dature.errors.location import ErrorContext, SkippedFieldSource
from dature.loading.context import build_error_ctx, coerce_flag_fields
from dature.loading.field_pass import (
    compute_default_fallback_errors,
    enrich_missing_factory_field_errors,
    merge_root_and_field_errors,
    run_source_field_pass,
)
from dature.loading.load_logging import log_field_origins, log_merge_step, log_single_source_load
from dature.loading.merge_runtime import LoadCtx, MergeConfig, MergeStepEvent, resolve_type_loaders
from dature.loading.retort import RetortCache
from dature.loading.source_loading import enrich_skipped_errors, prepare_loaded_source
from dature.loading.strict.check import StrictSourceEntry, run_strict_check
from dature.masking.detection import build_secret_paths
from dature.masking.masking import mask_json_value
from dature.merging.field_group import validate_all_field_groups
from dature.merging.predicate import ResolvedFieldGroup, build_field_group_paths, build_field_merge_map
from dature.nested_dict import ABSENT, collect_field_values, get_nested_value, set_nested_value
from dature.protocols import DataclassInstance
from dature.report import LoadReport, attach_load_report, build_merge_report, build_single_source_report
from dature.report_types import FieldSource
from dature.sources.base import IndexedSource
from dature.sources.protocol import FileSourceProtocol
from dature.strategies.field import FieldMergeResult, FieldMergeStrategy
from dature.strategies.source import SourceFirstFound, resolve_source_strategy
from dature.type_aliases import NOT_LOADED, JSONValue, TypeLoaderMap

logger = logging.getLogger("dature")


@dataclass(frozen=True, slots=True)
class _SingleData[T: DataclassInstance]:
    result: T
    error_ctx: ErrorContext


def load_single[T: DataclassInstance](  # noqa: PLR0913
    *,
    indexed: IndexedSource,
    schema: type[T],
    retort_cache: RetortCache,
    type_loaders: TypeLoaderMap | None,
    secret_paths: frozenset[str],
    masking: MaskingConfig,
    error_display: ErrorDisplayConfig,
    probe_retort: Retort | None,
    debug: bool,
) -> _SingleData[T]:
    """Load a single source into *schema* and return the result with its final error context.

    Parallel to ``load_and_merge`` for multi-source loading.  The key asymmetry: single-source
    defers field-pass errors and merges them with root-retort errors (so coercion failures and
    validator failures are reported together in one ExceptionGroup); multi-source raises per-source
    immediately.
    """
    source = indexed.source
    source_type_loaders = resolve_type_loaders(source, type_loaders)
    error_ctx = build_error_ctx(
        source,
        schema.__name__,
        secret_paths=secret_paths,
        masking=masking,
        error_display=error_display,
    )

    load_result = handle_load_errors(func=source.load_raw, ctx=error_ctx)
    prepared = prepare_loaded_source(
        load_result=load_result,
        source=source,
        schema=schema,
        dataclass_name=schema.__name__,
        base_error_ctx=error_ctx,
        skip_value=source.skip_field_if_invalid,
        secret_paths=secret_paths,
        log_prefix=f"[{schema.__name__}]",
        probe_retort=probe_retort,
        masking=masking,
        error_display=error_display,
    )
    raw_data = prepared.raw_data
    error_ctx = prepared.error_ctx  # may differ from pre-load ctx if nested_conflicts
    skipped_fields: dict[str, list[SkippedFieldSource]] = {}
    for path, skipped_source in prepared.skipped:
        skipped_fields.setdefault(path, []).append(skipped_source)

    format_name = source.format_name
    report: LoadReport | None = None
    if debug:
        source_path = source.display_file_path_for_errors() if isinstance(source, FileSourceProtocol) else None
        report_file_path = str(source_path) if source_path is not None else source.display_name()
        report = build_single_source_report(
            dataclass_name=schema.__name__,
            loader_type=format_name,
            file_path=report_file_path,
            raw_data=raw_data,
            secret_paths=secret_paths,
            masking=masking,
        )

    log_single_source_load(
        dataclass_name=schema.__name__,
        loader_type=format_name,
        file_path=source.display_name(),
        data=raw_data if isinstance(raw_data, dict) else {},
        secret_paths=secret_paths,
        masking=masking,
    )

    entry = _FieldPassEntry(
        indexed=indexed,
        own_raw=raw_data,
        resolved_type_loaders=source_type_loaders,
        error_ctx=error_ctx,
        loaded_data=prepared.loaded_data,
    )
    finalize_ctx = _FinalizeCtx(
        merged=raw_data,
        last_loaded=indexed,
        last_type_loaders=source_type_loaders,
        last_error_ctx=error_ctx,
        last_loaded_data=prepared.loaded_data,
        error_mode="defer",
        report_obj=report,
        skipped_fields=skipped_fields,
    )
    result = _finalize_load(
        ctx=finalize_ctx,
        field_pass_entries=[entry],
        schema=schema,
        retort_cache=retort_cache,
    )
    run_strict_check(
        schema=schema,
        entries=[StrictSourceEntry(raw=raw_data, error_ctx=error_ctx, file_content=prepared.file_content)],
    )
    return _SingleData(result=result, error_ctx=error_ctx)


@dataclass(frozen=True, slots=True)
class _MergedData[T: DataclassInstance]:
    result: T
    merged_raw: JSONValue
    last_loaded: IndexedSource
    last_type_loaders: TypeLoaderMap | None


@dataclass(frozen=True, slots=True)
class _FieldPassEntry:
    """Per-source inputs for the shared finalization tail."""

    indexed: IndexedSource
    own_raw: JSONValue
    resolved_type_loaders: TypeLoaderMap | None
    error_ctx: ErrorContext
    loaded_data: JSONValue


@dataclass(frozen=True, slots=True)
class _FinalizeCtx:
    """Bundled parameters for _finalize_load that describe the merge result and root-construction inputs.

    Also owns the attach-report/enrich-skipped-fields/raise triplet every raise site in this
    module needs, via :meth:`raise_with` — so that sequence lives in one place instead of being
    hand-rolled at each call site.
    """

    merged: JSONValue
    last_loaded: IndexedSource
    last_type_loaders: TypeLoaderMap | None
    last_error_ctx: ErrorContext
    last_loaded_data: JSONValue
    error_mode: Literal["defer", "immediate"]
    report_obj: LoadReport | None
    skipped_fields: dict[str, list[SkippedFieldSource]]

    def raise_with(self, schema: type, exc: DatureConfigError, *, from_none: bool = False) -> Never:
        """Attach the load report and re-raise *exc*, optionally suppressing the exception chain."""
        if self.report_obj is not None:
            attach_load_report(schema, self.report_obj)
        if self.skipped_fields:
            raise enrich_skipped_errors(exc, self.skipped_fields) from None
        if from_none:
            raise exc from None
        raise exc


def _run_field_passes(
    field_pass_entries: list[_FieldPassEntry],
    schema: type[DataclassInstance],
    retort_cache: RetortCache,
    ctx: _FinalizeCtx,
) -> tuple[set[str], list[FieldLoadError]]:
    """Run per-source field-pass validators; return (validated_names, deferred_errors).

    In ``"immediate"`` mode raises directly on the first source that fails.
    In ``"defer"`` mode accumulates errors for later merging with root-construction errors.
    """
    validated_field_names: set[str] = set()
    deferred_field_errors: list[FieldLoadError] = []

    for entry in field_pass_entries:
        source = entry.indexed.source
        own_raw = coerce_flag_fields(entry.own_raw, retort_cache.flag_field_names)
        if source.skip_field_if_invalid:
            if isinstance(own_raw, dict):
                validated_field_names.update(own_raw.keys())
            continue
        if not retort_cache.has_validators(entry.indexed):
            continue
        field_pass_result, field_pass_errors = run_source_field_pass(
            indexed=entry.indexed,
            raw=own_raw,
            schema=schema,
            retort_cache=retort_cache,
            resolved_type_loaders=entry.resolved_type_loaders,
            error_ctx=entry.error_ctx,
            loaded_data=entry.loaded_data,
        )
        if field_pass_errors:
            if ctx.error_mode == "immediate":
                field_pass_error = DatureConfigError(schema.__name__, field_pass_errors)
                ctx.raise_with(schema, field_pass_error)
            deferred_field_errors.extend(field_pass_errors)
        if field_pass_result is not None:
            validated_field_names.update(name for name, value in field_pass_result.items() if value is not NOT_LOADED)

    return validated_field_names, deferred_field_errors


def _raise_enriched_root_error[T](
    *,
    schema: type[T],
    retort_cache: RetortCache,
    ctx: _FinalizeCtx,
    root_exc: DatureConfigError,
    deferred_field_errors: list[FieldLoadError],
) -> Never:
    """Handle a ``DatureConfigError`` raised by root construction: enrich, merge, re-raise.

    Rewrites "Missing required field" errors for unsafe-``default_factory`` fields via
    ``enrich_missing_factory_field_errors``, then follows the same defer/report/skipped-fields
    branching ``_finalize_load`` already had. When nothing was actually rewritten (the common
    case — no unsafe-factory field in the schema), re-raises *root_exc* itself so its identity
    and traceback are preserved instead of wrapping it in a fresh exception for no reason.
    """
    original_errors = cast("list[FieldLoadError]", list(root_exc.exceptions))
    root_errors = enrich_missing_factory_field_errors(retort_cache.unsafe_default_factory_fields, original_errors)
    if ctx.error_mode == "defer":
        combined = merge_root_and_field_errors(schema.__name__, root_errors, deferred_field_errors)
        ctx.raise_with(schema, combined, from_none=True)
    if root_errors is original_errors:
        # Nothing was rewritten (the overwhelmingly common case: no unsafe-factory field in the
        # schema) — re-raise the original exception object itself, preserving its traceback,
        # instead of wrapping it in a fresh DatureConfigError for no reason.
        ctx.raise_with(schema, root_exc)
    enriched_exc = DatureConfigError(schema.__name__, root_errors)
    ctx.raise_with(schema, enriched_exc, from_none=True)


def _finalize_load[T: DataclassInstance](
    *,
    ctx: _FinalizeCtx,
    field_pass_entries: list[_FieldPassEntry],
    schema: type[T],
    retort_cache: RetortCache,
) -> T:
    """Shared finalization tail: coerce → per-source field-pass → construct → fallback.

    *ctx.error_mode* encodes the intentional single/multi asymmetry (D2):
    - ``"defer"`` (single-source): field-pass errors are accumulated and merged
      with root-construction errors so all failures surface in one ExceptionGroup.
    - ``"immediate"`` (multi-source): field-pass errors are raised per-source
      immediately, before root construction runs.
    """
    validated_field_names, deferred_field_errors = _run_field_passes(field_pass_entries, schema, retort_cache, ctx)

    merged = coerce_flag_fields(ctx.merged, retort_cache.flag_field_names)

    try:
        result: T = handle_load_errors(
            func=lambda: retort_cache.final_retort(
                ctx.last_loaded,
                resolved_type_loaders=ctx.last_type_loaders,
            ).load(merged, schema),
            ctx=ctx.last_error_ctx,
            loaded_data=ctx.last_loaded_data,
        )
    except DatureConfigError as root_exc:
        _raise_enriched_root_error(
            schema=schema,
            retort_cache=retort_cache,
            ctx=ctx,
            root_exc=root_exc,
            deferred_field_errors=deferred_field_errors,
        )

    if deferred_field_errors:
        field_pass_error = DatureConfigError(schema.__name__, deferred_field_errors)
        ctx.raise_with(schema, field_pass_error)

    fallback_errors = compute_default_fallback_errors(
        retort_cache.annotated_default_fields, validated_field_names, result
    )
    if fallback_errors:
        fallback_error = DatureConfigError(schema.__name__, fallback_errors)
        if ctx.report_obj is not None:
            attach_load_report(schema, ctx.report_obj)
        raise fallback_error

    if ctx.report_obj is not None:
        attach_load_report(result, ctx.report_obj)

    return result


def _run_field_strategy(
    strategy: FieldMergeStrategy,
    values: list[JSONValue],
    *,
    field_path: str,
    dataclass_name: str,
) -> tuple[JSONValue, list[int]]:
    """Run *strategy* and normalize its result to ``(value, contributor_indices)``.

    A plain return value means every input value took part; ``FieldMergeResult`` narrows that down.
    """
    result = strategy(values)
    if not isinstance(result, FieldMergeResult):
        return result, list(range(len(values)))

    contributors = list(result.contributors)
    invalid = (
        not contributors
        or len(set(contributors)) != len(contributors)
        or any(not isinstance(i, int) or not 0 <= i < len(values) for i in contributors)
    )
    if invalid:
        error = FieldLoadError(
            field_path=field_path.split("."),
            message=(
                f"field_merges strategy {type(strategy).__name__} returned invalid contributors "
                f"{contributors!r}: expected a non-empty list of unique indices in range({len(values)})"
            ),
        )
        raise DatureConfigError(dataclass_name, [error])
    return result.value, contributors


def apply_field_merges(
    merged: JSONValue,
    field_merge_strategies: dict[str, FieldMergeStrategy],
    *,
    ctx: LoadCtx,
    dataclass_name: str,
) -> JSONValue:
    raw_dicts = ctx.loaded_raw_dicts()
    loaded = ctx.loaded_field_sources()
    for field_path, field_strategy in field_merge_strategies.items():
        found = collect_field_values(raw_dicts, field_path)
        if not found:
            continue
        values = [value for _, value in found]
        aggregated, contributors = _run_field_strategy(
            field_strategy,
            values,
            field_path=field_path,
            dataclass_name=dataclass_name,
        )
        merged = set_nested_value(merged, field_path, aggregated)
        if get_nested_value(merged, field_path) is ABSENT:
            # `set_nested_value` silently no-ops when an intermediate segment of
            # `field_path` isn't a dict in `merged` (e.g. another source overrode
            # that whole subtree with a scalar/None) — surface that instead of
            # dropping the aggregated field_merges result on the floor.
            intermediate = field_path.rsplit(".", 1)[0]
            error = FieldLoadError(
                field_path=field_path.split("."),
                message=(
                    f"field_merges could not apply: intermediate path {intermediate!r} "
                    "was overridden with an incompatible value by another source"
                ),
            )
            raise DatureConfigError(dataclass_name, [error])
        field_sources: list[FieldSource] = []
        for i in contributors:
            pos, value = found[i]
            source_idx, entry = loaded[pos]
            field_sources.append(
                FieldSource(
                    source_index=source_idx,
                    source_file=entry.file_path,
                    source_loader_type=entry.loader_type,
                    value=value,
                ),
            )
        ctx.record_field_merge(field_path, aggregated, field_sources)
    return merged


def load_and_merge[T: DataclassInstance](  # noqa: C901, PLR0915
    *,
    merge_meta: MergeConfig,
    schema: type[T],
    retort_cache: RetortCache,
    debug: bool = False,
    secret_paths: frozenset[str] | None = None,
) -> _MergedData[T]:
    masking = merge_meta.config.masking
    if secret_paths is None:
        computed: frozenset[str] = frozenset()
        if masking.masking_mode != "none":
            extra_patterns = tuple(merge_meta.secret_field_names) if merge_meta.secret_field_names else ()
            computed = build_secret_paths(
                schema,
                base_patterns=merge_meta.config.masking.secret_field_names,
                extra_patterns=extra_patterns,
                field_mappings=tuple(s.field_mapping for s in merge_meta.sources),
            )
        secret_paths = computed

    strategy = resolve_source_strategy(
        merge_meta.strategy,
        dataclass_name=schema.__name__,
    )
    strategy_label = merge_meta.strategy if isinstance(merge_meta.strategy, str) else type(strategy).__name__

    on_merge_step: Callable[[MergeStepEvent], None] | None = None
    if logger.isEnabledFor(logging.DEBUG):

        def _log_merge_step(event: MergeStepEvent) -> None:
            log_merge_step(
                event=event,
                dataclass_name=schema.__name__,
                strategy_label=strategy_label,
                secret_paths=secret_paths,
                masking=masking,
            )

        on_merge_step = _log_merge_step

    field_merge_strategies = build_field_merge_map(
        merge_meta.field_merges,
        schema,
        dataclass_name=schema.__name__,
    )
    field_merge_paths = frozenset(field_merge_strategies.keys()) or None
    if field_merge_strategies and isinstance(strategy, SourceFirstFound):
        logger.warning(
            "[%s] field_merges is a no-op with strategy='first_found': only the first "
            "successfully loaded source is ever read, so there is never more than one "
            "value to combine.",
            schema.__name__,
        )

    ctx = LoadCtx(
        merge_meta=merge_meta,
        schema=schema,
        dataclass_name=schema.__name__,
        retort_cache=retort_cache,
        field_merge_paths=field_merge_paths,
        secret_paths=secret_paths,
        on_merge_step=on_merge_step,
    )

    field_group_paths: tuple[ResolvedFieldGroup, ...] = ()
    if merge_meta.field_groups:
        field_group_paths = build_field_group_paths(merge_meta.field_groups, schema)

    merged = strategy(merge_meta.sources, ctx)

    # Validation runs after the strategy so that raw_dicts reflects exactly the
    # sources the strategy consumed — short-circuiting strategies like
    # SourceFirstFound contribute only one source, while SourceLastWins iterates
    # every source via ctx.merge anyway. SourceRaiseOnConflict performs its
    # conflict check internally during its own __call__.
    if field_group_paths:
        loaded_entries = ctx.build_report().source_entries
        source_reprs = tuple(repr(merge_meta.sources[entry.index]) for entry in loaded_entries)
        validate_all_field_groups(
            raw_dicts=ctx.loaded_raw_dicts(),
            field_group_paths=field_group_paths,
            dataclass_name=schema.__name__,
            source_reprs=source_reprs,
            source_ctxs=ctx.loaded_source_ctxs(),
        )

    if field_merge_strategies:
        merged = apply_field_merges(
            merged,
            field_merge_strategies,
            ctx=ctx,
            dataclass_name=schema.__name__,
        )

    report = ctx.build_report()

    if report.last_loaded is None:
        if merge_meta.sources:
            msg = f"All {len(merge_meta.sources)} source(s) failed to load"
        else:
            msg = "load() requires at least one Source for merge"
        source_error = SourceLoadError(message=msg)
        raise DatureConfigError(schema.__name__, [source_error])
    last_loaded = report.last_loaded

    masked_merged = mask_json_value(merged, secret_paths=secret_paths, masking=masking)
    logger.debug(
        "[%s] Merged result (strategy=%s, %d sources): %s",
        schema.__name__,
        strategy_label,
        len(report.raw_dicts),
        masked_merged,
    )

    frozen_entries = tuple(report.source_entries)
    field_origins = ctx.field_origins()

    log_field_origins(
        dataclass_name=schema.__name__,
        field_origins=field_origins,
        secret_paths=secret_paths,
        masking=masking,
    )

    report_obj: LoadReport | None = None
    if debug:
        report_obj = build_merge_report(
            dataclass_name=schema.__name__,
            strategy=strategy,
            source_entries=frozen_entries,
            field_origins=field_origins,
            merged_data=merged,
            secret_paths=secret_paths,
            masking=masking,
        )

    last_type_loaders = report.last_type_loaders
    last_source_ctx = report.source_ctxs[-1]
    last_error_ctx = last_source_ctx.error_ctx

    field_pass_entries = [
        _FieldPassEntry(
            indexed=src_indexed,
            own_raw=raw_dict,
            resolved_type_loaders=resolve_type_loaders(src_indexed.source, merge_meta.type_loaders),
            error_ctx=source_ctx.error_ctx,
            loaded_data=source_ctx.loaded_data,
        )
        for src_indexed, raw_dict, source_ctx in ctx.loaded_sources()
    ]
    finalize_ctx = _FinalizeCtx(
        merged=merged,
        last_loaded=last_loaded,
        last_type_loaders=last_type_loaders,
        last_error_ctx=last_error_ctx,
        last_loaded_data=last_source_ctx.loaded_data,
        error_mode="immediate",
        report_obj=report_obj,
        skipped_fields=report.skipped_fields,
    )
    result = _finalize_load(
        ctx=finalize_ctx,
        field_pass_entries=field_pass_entries,
        schema=schema,
        retort_cache=retort_cache,
    )
    run_strict_check(
        schema=schema,
        entries=[StrictSourceEntry.from_source_context(raw, source_ctx) for _, raw, source_ctx in ctx.loaded_sources()],
    )
    return _MergedData(
        result=result,
        merged_raw=merged,
        last_loaded=last_loaded,
        last_type_loaders=last_type_loaders,
    )
