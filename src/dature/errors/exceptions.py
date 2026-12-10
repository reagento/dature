from collections.abc import Sequence
from types import TracebackType
from typing import ClassVar, Self

from dature.config import ErrorDisplayConfig, resolve_error_display
from dature.errors.loc_types import SourceLocation
from dature.errors.rendering import format_location, format_path
from dature.errors.traceback_trim import user_frames_only
from dature.type_aliases import JSONValue


class DatureError(Exception):
    """Base dature error."""

    @property
    def __traceback__(self) -> TracebackType | None:
        """Traceback with dature's own frames stripped, so only caller frames show."""
        return user_frames_only(super().__traceback__)

    @__traceback__.setter
    def __traceback__(self, value: TracebackType | None) -> None:  # pyright: ignore[reportIncompatibleVariableOverride]
        super().with_traceback(value)


class ValidatorTypeError(DatureError):
    """Raised at schema-build time when a V-predicate is incompatible with a field's type.

    Unlike FieldLoadError, this is not a data-validation failure — it signals that
    the schema itself is ill-formed (e.g., ``V.len()`` applied to an ``int`` field).
    It is raised before any configuration data is read.
    """

    def __init__(
        self,
        *,
        field_path: list[str],
        message: str,
    ) -> None:
        self.field_path = field_path
        self.message = message
        super().__init__(message)


class FieldLoadError(DatureError):
    def __init__(
        self,
        *,
        field_path: list[str],
        message: str,
        input_value: JSONValue = None,
        locations: list[SourceLocation] | None = None,
        error_display: ErrorDisplayConfig | None = None,
    ) -> None:
        self.field_path = field_path
        self.message = message
        self.input_value = input_value
        self.locations = locations or []
        self.error_display = error_display if error_display is not None else resolve_error_display()
        super().__init__(self._format())

    def _format(self) -> str:
        lines = [f"  [{format_path(self.field_path)}]  {self.message}"]
        last_idx = len(self.locations) - 1
        for i, loc in enumerate(self.locations):
            lines.extend(format_location(loc, error_display=self.error_display, last=i == last_idx))
        return "\n".join(lines)


class MergeConflictFieldError(DatureError):
    def __init__(
        self,
        *,
        field_path: list[str],
        message: str,
        locations: list[SourceLocation],
        error_display: ErrorDisplayConfig | None = None,
    ) -> None:
        self.field_path = field_path
        self.message = message
        self.locations = locations
        self.error_display = error_display if error_display is not None else resolve_error_display()
        super().__init__(self._format())

    def _format(self) -> str:
        lines = [f"  [{format_path(self.field_path)}]  {self.message}"]
        for loc in self.locations:
            lines.extend(format_location(loc, error_display=self.error_display))
        return "\n".join(lines)


class SourceLoadError(DatureError):
    def __init__(
        self,
        *,
        message: str,
        location: SourceLocation | None = None,
    ) -> None:
        self.message = message
        self.location = location
        super().__init__(message)


class MissingEnvVarError(DatureError):
    def __init__(
        self,
        *,
        var_name: str,
        position: int,
        source_text: str,
        field_path: list[str] | None = None,
        location: SourceLocation | None = None,
        error_display: ErrorDisplayConfig | None = None,
    ) -> None:
        self.var_name = var_name
        self.position = position
        self.source_text = source_text
        self.field_path = field_path or []
        self.location = location
        self.error_display = error_display if error_display is not None else resolve_error_display()
        super().__init__(
            f"Environment variable '{var_name}' is not set (position {position} in '{source_text}')",
        )


class DatureErrorGroup(ExceptionGroup[DatureError]):
    """Base for dature exception groups; subclasses add domain-specific context."""

    error_noun: ClassVar[str] = "errors"
    """Plural noun for this group's sub-exceptions, used by ``raise_truncated`` to phrase
    the "... and N more <error_noun> (M total)" note left when output is capped."""

    @property
    def __traceback__(self) -> TracebackType | None:
        """Traceback with dature's own frames stripped, so only caller frames show."""
        return user_frames_only(super().__traceback__)

    @__traceback__.setter
    def __traceback__(self, value: TracebackType | None) -> None:  # pyright: ignore[reportIncompatibleVariableOverride]
        super().with_traceback(value)

    def derive(self, excs: "Sequence[DatureError]", /) -> "Self":  # type: ignore[override]
        return self.__class__(self.args[0], list(excs))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({str(self)!r}, {list(self.exceptions)!r})"


class DatureConfigError(DatureErrorGroup):
    dataclass_name: str

    def __init__(
        self,
        dataclass_name: str,
        _errors: Sequence[DatureError | BaseException],
    ) -> None:
        self.dataclass_name = dataclass_name

    def derive(self, excs: Sequence[DatureError], /) -> Self:  # type: ignore[override]
        return self.__class__(self.dataclass_name, list(excs))

    def __str__(self) -> str:
        return f"{self.dataclass_name} loading errors ({len(self.exceptions)})"


class EnvVarExpandError(DatureErrorGroup):
    error_noun: ClassVar[str] = "missing environment variables"

    def __str__(self) -> str:
        return self._format(f"Missing environment variables ({len(self.exceptions)})")

    def _format(self, header: str) -> str:
        lines: list[str] = [header, ""]
        for err in self.exceptions:
            if not isinstance(err, MissingEnvVarError):
                continue
            lines.append(f"  [{format_path(err.field_path)}]  Missing environment variable '{err.var_name}'")
            if err.location is not None:
                lines.extend(format_location(err.location, error_display=err.error_display))
            lines.append("")
        return "\n".join(lines)


class ConfigEnvVarExpandError(EnvVarExpandError, DatureConfigError):
    def __str__(self) -> str:
        return self._format(f"{self.dataclass_name} env expand errors ({len(self.exceptions)})")


class MergeConflictError(DatureConfigError):
    error_noun: ClassVar[str] = "merge conflicts"

    def __str__(self) -> str:
        lines = [f"{self.dataclass_name} merge conflicts ({len(self.exceptions)})", ""]
        for exc in self.exceptions:
            lines.append(str(exc))
            lines.append("")
        return "\n".join(lines)


class FieldGroupViolationError(DatureError):
    def __init__(  # noqa: PLR0913
        self,
        *,
        group_fields: tuple[str, ...],
        changed_fields: tuple[str, ...],
        unchanged_fields: tuple[str, ...],
        changed_sources: tuple[str, ...],
        unchanged_sources: tuple[str, ...],
        source_index: int,
        changed_locations: tuple[tuple[SourceLocation, ...], ...] = (),
        unchanged_locations: tuple[tuple[SourceLocation, ...], ...] = (),
        error_display: ErrorDisplayConfig | None = None,
    ) -> None:
        self.group_fields = group_fields
        self.changed_fields = changed_fields
        self.unchanged_fields = unchanged_fields
        self.changed_sources = changed_sources
        self.unchanged_sources = unchanged_sources
        self.source_index = source_index
        self.changed_locations = changed_locations
        self.unchanged_locations = unchanged_locations
        self.error_display = error_display if error_display is not None else resolve_error_display()
        super().__init__(self._format())

    def _format_column(
        self,
        label: str,
        fields: tuple[str, ...],
        sources: tuple[str, ...],
        locations: tuple[tuple[SourceLocation, ...], ...],
    ) -> list[str]:
        if not any(locations):
            parts = [f"{field} (from source {src})" for field, src in zip(fields, sources, strict=True)]
            return [f"    {label} {', '.join(parts)}"]

        lines: list[str] = []
        for i, (field, src) in enumerate(zip(fields, sources, strict=True)):
            field_locations = locations[i] if i < len(locations) else ()
            if not field_locations:
                lines.append(f"    {label} {field} (from source {src})")
                continue
            lines.append(f"    {label} {field}")
            last_idx = len(field_locations) - 1
            for j, loc in enumerate(field_locations):
                lines.extend(format_location(loc, error_display=self.error_display, last=j == last_idx, indent="     "))
        return lines

    def _format(self) -> str:
        group_str = ", ".join(self.group_fields)
        lines = [f"  Field group ({group_str}) partially overridden in source {self.source_index}"]
        lines.extend(
            self._format_column("changed:  ", self.changed_fields, self.changed_sources, self.changed_locations)
        )
        lines.extend(
            self._format_column("unchanged:", self.unchanged_fields, self.unchanged_sources, self.unchanged_locations),
        )
        return "\n".join(lines)


class FieldGroupError(DatureConfigError):
    error_noun: ClassVar[str] = "field group errors"

    def __str__(self) -> str:
        return f"{self.dataclass_name} field group errors ({len(self.exceptions)})"


class UnknownKeyError(DatureError):
    """Raised (or logged) under ``strict`` mode for a source key that maps to no schema field."""

    def __init__(
        self,
        *,
        field_path: list[str],
        source_repr: str,
        locations: list[SourceLocation] | None = None,
        error_display: ErrorDisplayConfig | None = None,
    ) -> None:
        self.field_path = field_path
        self.source_repr = source_repr
        self.locations = locations or []
        self.error_display = error_display if error_display is not None else resolve_error_display()
        super().__init__(self._format())

    def _format(self) -> str:
        path_str = format_path(self.field_path)
        lines = [f"  [{path_str}]  Config value '{path_str}' was unused (from {self.source_repr})"]
        last_idx = len(self.locations) - 1
        for i, loc in enumerate(self.locations):
            lines.extend(format_location(loc, error_display=self.error_display, last=i == last_idx))
        return "\n".join(lines)


class StrictModeError(DatureConfigError):
    error_noun: ClassVar[str] = "unknown config keys"

    def __str__(self) -> str:
        return f"{self.dataclass_name} unknown config keys ({len(self.exceptions)})"


class CrossRefError(DatureError):
    def __init__(
        self,
        *,
        ref: str,
        message: str,
        field_path: list[str] | None = None,
    ) -> None:
        self.ref = ref
        self.message = message
        self.field_path = field_path or []
        super().__init__(message)


class CrossRefExpandError(DatureErrorGroup):
    error_noun: ClassVar[str] = "cross-source reference errors"

    def __str__(self) -> str:
        lines: list[str] = [f"Cross-source reference errors ({len(self.exceptions)})", ""]
        for err in self.exceptions:
            if not isinstance(err, CrossRefError):
                continue
            path_str = format_path(err.field_path) if err.field_path else ""
            prefix = f"  [{path_str}]  " if path_str else "  "
            lines.append(f"{prefix}{err.ref!r}: {err.message}")
            lines.append("")
        return "\n".join(lines)
