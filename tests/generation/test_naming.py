"""Tests for renaming a value tree into the keys a source reads.

The round-trip cases at the top generate a file and load it back through the
matching source: that is the only check that proves a renamed key is the one the
loader looks for. The unit cases below pin the naming rules themselves.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from dature import Absolute, EnvFileSource, F, load
from dature.generation.naming import NamingSpec, apply_naming
from dature.generation.tree import Leaf, Section, build_tree
from tests.generation.helpers import (
    FILE_SOURCES,
    Db,
    Flat,
    Settings,
    as_dict,
    retarget,
    twin_schema,
    write_document,
)


@dataclass
class Clash:
    """A root field named like a nested one: an alias on the nested field must not touch it."""

    host: str = "root"
    db: Db = field(default_factory=Db)


@dataclass
class Reserved:
    """Field names that need a trailing underscore to dodge a reserved word."""

    type_: str = "a"
    class_name_: str = "b"


class TestNamingRoundTrip:
    @pytest.mark.parametrize("fmt_name", list(FILE_SOURCES))
    @pytest.mark.parametrize(
        "spec",
        [
            pytest.param(NamingSpec(), id="plain"),
            pytest.param(NamingSpec(prefix="app"), id="prefix"),
            pytest.param(NamingSpec(prefix="app.outer"), id="nested-prefix"),
        ],
    )
    def test_prefix(self, tmp_path: Path, spec: NamingSpec, fmt_name: str) -> None:
        path = write_document(tmp_path, Flat, spec, fmt_name)
        twin, _ = twin_schema(Flat)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path, prefix=spec.prefix), schema=twin)

        assert as_dict(loaded) == as_dict(Flat())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    @pytest.mark.parametrize(
        "spec",
        [
            pytest.param(NamingSpec(name_style="lower_camel"), id="camel"),
            pytest.param(NamingSpec(name_style="upper_snake"), id="upper-snake"),
            pytest.param(NamingSpec(name_style="lower_kebab"), id="kebab"),
        ],
    )
    def test_name_style_round_trip(self, tmp_path: Path, spec: NamingSpec, fmt_name: str) -> None:
        path = write_document(tmp_path, Settings, spec, fmt_name)
        twin, _ = twin_schema(Settings)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path, name_style=spec.name_style), schema=twin)

        assert as_dict(loaded) == as_dict(Settings())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    @pytest.mark.parametrize(
        "mapping",
        [
            pytest.param({F[Settings].app_name: "title"}, id="same-level"),
            pytest.param({F[Settings].app_name: "meta.title"}, id="dotted-literal"),
            pytest.param({F[Settings].db.host: "db.hostname"}, id="nested"),
            pytest.param({F[Settings].db.host: "hostname"}, id="cross-level"),
        ],
    )
    def test_alias_round_trip(self, tmp_path: Path, fmt_name: str, mapping: dict[Any, Any]) -> None:
        path = write_document(tmp_path, Settings, NamingSpec(field_mapping=mapping), fmt_name)
        twin, twins = twin_schema(Settings)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path, field_mapping=retarget(mapping, twins)), schema=twin)

        assert as_dict(loaded) == as_dict(Settings())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    def test_absolute_alias_ignores_prefix(self, tmp_path: Path, fmt_name: str) -> None:
        mapping = {F[Settings].app_name: Absolute("ROOT_TITLE")}
        path = write_document(tmp_path, Settings, NamingSpec(prefix="app", field_mapping=mapping), fmt_name)
        twin, twins = twin_schema(Settings)

        loaded: Any = load(
            FILE_SOURCES[fmt_name](file=path, prefix="app", field_mapping=retarget(mapping, twins)),
            schema=twin,
        )

        assert as_dict(loaded) == as_dict(Settings())


class TestAliasNameClash:
    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    @pytest.mark.parametrize(
        ("mapping", "prefix"),
        [
            pytest.param({F[Clash].db.host: "alias"}, None, id="relative"),
            pytest.param({F[Clash].db.host: Absolute("DB_HOST")}, "app", id="absolute"),
        ],
    )
    def test_alias_of_a_nested_field_leaves_the_root_field_alone(
        self, tmp_path: Path, fmt_name: str, mapping: dict[Any, Any], prefix: str | None
    ) -> None:
        path = write_document(tmp_path, Clash, NamingSpec(prefix=prefix, field_mapping=mapping), fmt_name)
        twin, twins = twin_schema(Clash)

        loaded: Any = load(
            FILE_SOURCES[fmt_name](file=path, prefix=prefix, field_mapping=retarget(mapping, twins)),
            schema=twin,
        )

        assert as_dict(loaded) == as_dict(Clash())


class TestTrailingUnderscore:
    """adaptix trims the trailing ``_`` before applying ``name_style``."""

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    @pytest.mark.parametrize(
        "spec",
        [
            pytest.param(NamingSpec(), id="plain"),
            pytest.param(NamingSpec(name_style="upper_camel"), id="upper-camel"),
        ],
    )
    def test_round_trip(self, tmp_path: Path, spec: NamingSpec, fmt_name: str) -> None:
        path = write_document(tmp_path, Reserved, spec, fmt_name)
        twin, _ = twin_schema(Reserved)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path, name_style=spec.name_style), schema=twin)

        assert as_dict(loaded) == as_dict(Reserved())

    def test_env_round_trip(self, tmp_path: Path) -> None:
        path = write_document(tmp_path, Reserved, NamingSpec(flat=True), "env")
        twin, _ = twin_schema(Reserved)

        loaded: Any = load(EnvFileSource(file=path), schema=twin)

        assert as_dict(loaded) == as_dict(Reserved())


class TestEnvRoundTrip:
    """Env keys are flat and uppercase — a distinct rule set from the file formats."""

    @pytest.mark.parametrize(
        "spec",
        [
            pytest.param(NamingSpec(flat=True), id="plain"),
            pytest.param(NamingSpec(prefix="APP_", flat=True), id="prefix"),
            # ``_`` cannot be used: EnvFileSource splits the key after the prefix by it,
            # so a multi-word field name would be read as two nested segments.
            pytest.param(NamingSpec(prefix="APP_", nested_sep="::", flat=True), id="custom-sep"),
        ],
    )
    def test_env_nesting_round_trip(self, tmp_path: Path, spec: NamingSpec) -> None:
        path = write_document(tmp_path, Settings, spec, "env")
        twin, _ = twin_schema(Settings)

        loaded: Any = load(
            EnvFileSource(file=path, prefix=spec.prefix, nested_sep=spec.nested_sep),
            schema=twin,
        )

        assert as_dict(loaded) == as_dict(Settings())

    @pytest.mark.parametrize("alias", ["TITLE", "serverTitle"])
    def test_env_alias_round_trip(self, tmp_path: Path, alias: str) -> None:
        mapping = {F[Settings].app_name: alias}
        path = write_document(tmp_path, Settings, NamingSpec(prefix="APP_", flat=True, field_mapping=mapping), "env")
        twin, twins = twin_schema(Settings)

        loaded: Any = load(
            EnvFileSource(file=path, prefix="APP_", field_mapping=retarget(mapping, twins)),
            schema=twin,
        )

        assert as_dict(loaded) == as_dict(Settings())


@dataclass
class Inner:
    inner_name: str = "i"


@dataclass
class Outer:
    top_name: str = "t"
    inner: Inner = field(default_factory=Inner)


def _outer_section() -> Section:
    return build_tree(Outer)


_INNER = Section(children={"inner_name": Leaf(value="i", type_repr="str")})


class TestApplyNaming:
    def test_without_options_keys_are_plain_field_names(self) -> None:
        result = apply_naming(_outer_section(), NamingSpec())

        assert result.children == {
            "top_name": Leaf(value="t", type_repr="str"),
            "inner": _INNER,
        }

    def test_a_dotted_prefix_nests_the_document(self) -> None:
        result = apply_naming(_outer_section(), NamingSpec(prefix="app.outer"))

        assert result.children == {"app": Section(children={"outer": Section(children=_outer_section().children)})}

    def test_name_style_applies_at_every_level(self) -> None:
        result = apply_naming(_outer_section(), NamingSpec(name_style="lower_camel"))

        assert result.children == {
            "topName": Leaf(value="t", type_repr="str"),
            "inner": Section(children={"innerName": Leaf(value="i", type_repr="str")}),
        }

    def test_an_alias_replaces_the_styled_key(self) -> None:
        result = apply_naming(
            _outer_section(),
            NamingSpec(name_style="upper_snake", field_mapping={F[Outer].top_name: "title"}),
        )

        assert result.children == {
            "title": Leaf(value="t", type_repr="str"),
            "INNER": Section(children={"INNER_NAME": Leaf(value="i", type_repr="str")}),
        }

    def test_a_nested_alias_is_written_at_its_own_level(self) -> None:
        result = apply_naming(_outer_section(), NamingSpec(field_mapping={F[Outer].inner.inner_name: "handle"}))

        assert result.children == {
            "top_name": Leaf(value="t", type_repr="str"),
            "inner": Section(children={"handle": Leaf(value="i", type_repr="str")}),
        }

    def test_an_absolute_alias_lands_beside_the_prefix(self) -> None:
        result = apply_naming(
            _outer_section(),
            NamingSpec(prefix="app", field_mapping={F[Outer].top_name: Absolute("ROOT_TITLE")}),
        )

        assert result.children == {
            "ROOT_TITLE": Leaf(value="t", type_repr="str"),
            "app": Section(children={"inner": _INNER}),
        }

    @pytest.mark.parametrize(
        "spec",
        [
            pytest.param(NamingSpec(flat=True), id="no-prefix"),
            pytest.param(NamingSpec(prefix="APP_", flat=True), id="prefix"),
            pytest.param(NamingSpec(prefix="APP_", nested_sep="::", flat=True), id="custom-sep"),
        ],
    )
    def test_flat_keys_join_the_segments(self, spec: NamingSpec) -> None:
        sep = spec.nested_sep
        result = apply_naming(_outer_section(), spec)

        assert result.children == {
            f"{spec.prefix or ''}TOP_NAME": Leaf(value="t", type_repr="str"),
            f"{spec.prefix or ''}INNER{sep}INNER_NAME": Leaf(value="i", type_repr="str"),
        }

    def test_a_section_without_a_schema_is_passed_through(self) -> None:
        section = Section(children={"a": Leaf(value=1, type_repr="int")})

        assert apply_naming(section, NamingSpec(name_style="upper_camel")) == section

    def test_the_root_keeps_its_doc_and_schema(self) -> None:
        section = Section(children={"a": Leaf(value=1, type_repr="int")}, doc="root", schema=Outer)

        result = apply_naming(section, NamingSpec(prefix="app"))

        assert (result.doc, result.schema) == ("root", Outer)
