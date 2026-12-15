from dataclasses import dataclass

from dature.config import ErrorDisplayConfig
from dature.errors import SourceLocation
from dature.errors.exceptions import FieldGroupError, FieldGroupViolationError
from dature.errors.location import SourceContext, resolve_source_location
from dature.merging.deep_merge import deep_merge_last_wins
from dature.merging.predicate import ResolvedFieldGroup
from dature.nested_dict import ABSENT, collect_leaf_paths, get_nested_value
from dature.type_aliases import JSONValue


@dataclass(frozen=True, slots=True)
class FieldGroupContext:
    source_reprs: tuple[str, ...]
    field_origins: dict[str, int]
    dataclass_name: str
    source_ctxs: list[SourceContext] | None = None
    """Per-source error contexts, in the same order as the validated raw dicts. When ``None``,
    violations fall back to a plain ``(from source <repr>)`` description without file locations."""


def _locate(path: str, source_idx: int | None, ctx: FieldGroupContext) -> tuple[SourceLocation, ...]:
    if source_idx is None or ctx.source_ctxs is None:
        return ()
    source_ctx = ctx.source_ctxs[source_idx]
    return tuple(
        resolve_source_location(
            path.split("."),
            source_ctx.error_ctx,
            source_ctx.file_content,
            loaded_data=source_ctx.loaded_data,
        ),
    )


def validate_field_groups(
    *,
    base: JSONValue,
    source: JSONValue,
    field_group_paths: tuple[ResolvedFieldGroup, ...],
    source_index: int,
    ctx: FieldGroupContext,
) -> None:
    violations: list[FieldGroupViolationError] = []
    error_display: ErrorDisplayConfig | None = None
    if ctx.source_ctxs is not None:
        error_display = ctx.source_ctxs[source_index].error_ctx.error_display

    for group in field_group_paths:
        changed: list[str] = []
        changed_idxs: list[int] = []
        unchanged: list[str] = []
        unchanged_idxs: list[int | None] = []

        for path in group.paths:
            source_val = get_nested_value(source, path)
            if source_val is ABSENT:
                unchanged.append(path)
                unchanged_idxs.append(ctx.field_origins.get(path))
                continue
            base_val = get_nested_value(base, path)
            if source_val == base_val:
                unchanged.append(path)
                origin_idx = ctx.field_origins.get(path)
                unchanged_idxs.append(source_index if origin_idx is None else origin_idx)
            else:
                changed.append(path)
                changed_idxs.append(source_index)

        if changed and unchanged:
            violations.append(
                FieldGroupViolationError(
                    group_fields=group.paths,
                    changed_fields=tuple(changed),
                    unchanged_fields=tuple(unchanged),
                    changed_sources=tuple(ctx.source_reprs[i] for i in changed_idxs),
                    unchanged_sources=tuple("none" if i is None else ctx.source_reprs[i] for i in unchanged_idxs),
                    source_index=source_index,
                    changed_locations=tuple(_locate(p, i, ctx) for p, i in zip(changed, changed_idxs, strict=True)),
                    unchanged_locations=tuple(
                        _locate(p, i, ctx) for p, i in zip(unchanged, unchanged_idxs, strict=True)
                    ),
                    error_display=error_display,
                ),
            )

    if violations:
        raise FieldGroupError(ctx.dataclass_name, violations)


def validate_all_field_groups(
    *,
    raw_dicts: list[JSONValue],
    field_group_paths: tuple[ResolvedFieldGroup, ...],
    dataclass_name: str,
    source_reprs: tuple[str, ...],
    source_ctxs: list[SourceContext] | None = None,
) -> None:
    """Run field-group consistency validation across all sources in *raw_dicts*.

    Simulates the merge step-by-step so each source is validated against the
    cumulative state that precedes it — the same order the merge strategy would apply.
    Raises ``FieldGroupError`` on the first violation found.

    When *source_ctxs* is given (one per entry of *raw_dicts*), each violation also carries
    the file location (line, caret, path) of every field in the group.
    """
    merged: JSONValue = {}
    field_origins: dict[str, int] = {}
    ctx = FieldGroupContext(
        source_reprs=source_reprs,
        field_origins=field_origins,
        dataclass_name=dataclass_name,
        source_ctxs=source_ctxs,
    )
    for step_index, raw in enumerate(raw_dicts):
        validate_field_groups(
            base=merged,
            source=raw,
            field_group_paths=field_group_paths,
            source_index=step_index,
            ctx=ctx,
        )
        for leaf_path in collect_leaf_paths(raw):
            field_origins[leaf_path] = step_index
        merged = deep_merge_last_wins(merged, raw)
