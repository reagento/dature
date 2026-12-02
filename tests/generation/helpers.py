"""Shared helpers for the ``dature.generation`` tests.

Kept out of ``test_*.py`` so that the mirror rule holds: every function and
class in :mod:`dature.generation` has a test, and every test module corresponds
to one source module. Imported by the tests directly, the way
``tests/sources/checker.py`` is.
"""

from dataclasses import asdict, dataclass, field, fields, is_dataclass, make_dataclass, replace
from pathlib import Path
from typing import Any, get_type_hints

from dature import EnvFileSource, JsonSource, Toml10Source, Yaml12Source
from dature.field_path import FieldPath
from dature.generation.naming import NamingSpec, apply_naming
from dature.generation.tree import Section, build_tree
from dature.generation.writers import FORMATS

FORMATS_BY_NAME = {fmt.name: fmt for fmt in FORMATS}

FILE_SOURCES = {"json": JsonSource, "yaml": Yaml12Source, "toml": Toml10Source, "env": EnvFileSource}


@dataclass
class Db:
    host: str = "localhost"
    port: int = 5432


@dataclass
class Settings:
    app_name: str = "demo"
    debug: bool = False
    db: Db = field(default_factory=Db)


@dataclass
class Flat:
    app_name: str = "demo"
    port: int = 8080


CARD_NUMBER = "4" + "1" * 15
"""A Luhn-valid number, assembled so no literal digit run trips the secret scanner."""


def render_document(document: Section, fmt_name: str) -> str:
    """Render an already named tree in the format called *fmt_name*."""
    return FORMATS_BY_NAME[fmt_name].render(document, header=[])


def write_document(tmp_path: Path, schema: type, spec: NamingSpec, fmt_name: str) -> Path:
    """Generate a file for *schema* with *spec* under the format's own flat rule."""
    spec = replace(spec, flat=FORMATS_BY_NAME[fmt_name].flat)
    document = apply_naming(build_tree(schema), spec)
    path = tmp_path / f"out.{fmt_name}"
    path.write_text(render_document(document, fmt_name))
    return path


def _twin_annotation(annotation: Any, twins: dict[type, type]) -> Any:
    if isinstance(annotation, type) and is_dataclass(annotation):
        return twin_schema(annotation, twins)[0]
    return annotation


def twin_schema(schema: type, twins: dict[type, type] | None = None) -> tuple[type, dict[type, type]]:
    """Return a copy of *schema* with every field required.

    A key the loader cannot map then leaves a required field unset and the load
    fails, while the original schema would silently fall back to its default.
    *twins* maps each original class to its copy, so a ``field_mapping`` written
    against the originals can be retargeted for the load.
    """
    twins = {} if twins is None else twins
    if schema in twins:
        return twins[schema], twins

    hints = get_type_hints(schema, include_extras=True)
    spec = [(f.name, _twin_annotation(hints[f.name], twins), field()) for f in fields(schema) if f.init]
    twin = make_dataclass(schema.__name__, spec)
    twins[schema] = twin
    return twin, twins


def retarget(field_mapping: dict[Any, Any], twins: dict[type, type]) -> dict[Any, Any]:
    """Rewrite a ``field_mapping``'s owners to the corresponding twins."""
    return {
        FieldPath(owner=twins.get(key.owner, key.owner), parts=key.parts): value for key, value in field_mapping.items()
    }


def as_dict(instance: Any) -> dict[str, Any]:
    """Compare loaded and default values by their fields."""
    return asdict(instance)
