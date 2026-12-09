"""Tests for merging a generated document into an existing file."""

from typing import Any

import pytest

from dature.generation.tree import Leaf, Required, Section
from dature.generation.update import ExistingFileError, is_filled, merge_document, read_existing
from tests.generation.helpers import FORMATS_BY_NAME, render_document

NESTED = Section(
    children={
        "app": Section(
            children={
                "name": Leaf(value="demo", type_repr="str"),
                "port": Leaf(value=80, type_repr="int"),
                "host": Required(type_repr="str"),
            },
        ),
    },
)
FLAT = Section(
    children={
        "app.name": Leaf(value="demo", type_repr="str"),
        "app.port": Leaf(value=80, type_repr="int"),
        "app.host": Required(type_repr="str"),
    },
)


FLAT_ENV = Section(
    children={
        "APP_NAME": Leaf(value="demo", type_repr="str"),
        "APP_PORT": Leaf(value=80, type_repr="int"),
        "APP_HOST": Required(type_repr="str"),
    },
)


class TestIsFilled:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            pytest.param(None, False, id="none"),
            pytest.param("", False, id="empty-string"),
            pytest.param("   ", False, id="blank-string"),
            pytest.param("x", True, id="text"),
            pytest.param(False, True, id="false"),
            pytest.param(0, True, id="zero"),
            pytest.param([], True, id="empty-list"),
            pytest.param({}, True, id="empty-dict"),
        ],
    )
    def test_only_a_placeholder_is_not_filled(self, value: Any, expected: bool) -> None:
        assert is_filled(value) is expected


class TestReadExisting:
    @pytest.mark.parametrize(
        ("fmt_name", "expected"),
        [
            pytest.param("json", {"app": {"name": "demo", "port": 80, "host": None}}, id="json"),
            pytest.param("json5", {"app": {"name": "demo", "port": 80, "host": None}}, id="json5"),
            pytest.param("yaml", {"app": {"name": "demo", "port": 80, "host": None}}, id="yaml"),
            pytest.param("toml", {"app": {"name": "demo", "port": 80, "host": ""}}, id="toml"),
            pytest.param("ini", {"app": {"name": "demo", "port": "80", "host": ""}}, id="ini"),
        ],
    )
    def test_a_nested_format_reads_back_what_it_wrote(self, fmt_name: str, expected: dict[str, Any]) -> None:
        text = render_document(NESTED, fmt_name)

        assert dict(read_existing(FORMATS_BY_NAME[fmt_name], text)) == expected

    @pytest.mark.parametrize(
        ("fmt_name", "document", "expected"),
        [
            pytest.param("markdown", FLAT, {"app.name": "demo", "app.port": "80", "app.host": ""}, id="markdown"),
            pytest.param("env", FLAT_ENV, {"APP_NAME": "demo", "APP_PORT": "80", "APP_HOST": ""}, id="env"),
        ],
    )
    def test_a_flat_format_reads_back_what_it_wrote(
        self,
        fmt_name: str,
        document: Section,
        expected: dict[str, Any],
    ) -> None:
        text = render_document(document, fmt_name)

        assert dict(read_existing(FORMATS_BY_NAME[fmt_name], text)) == expected

    def test_env_follows_the_loader_quoting_rules(self) -> None:
        text = "# comment\n\nA=1\nB = \"two words\"\nC='q'\nno equals sign\nD=a=b\n"

        assert dict(read_existing(FORMATS_BY_NAME["env"], text)) == {"A": "1", "B": "two words", "C": "q", "D": "a=b"}

    def test_markdown_unescapes_pipes_and_ignores_other_columns(self) -> None:
        text = (
            "<!-- header -->\n\n"
            "| Key | Type | Required | Default | Description |\n"
            "|---|---|---|---|---|\n"
            "| a | str | no | x\\|y | some \\| text |\n"
            "| b | str | yes |  |  |\n"
            "not a row\n"
        )

        assert dict(read_existing(FORMATS_BY_NAME["markdown"], text)) == {"a": "x|y", "b": ""}

    @pytest.mark.parametrize(
        ("fmt_name", "text"),
        [
            pytest.param("json", "{not json", id="json"),
            pytest.param("json", "[1, 2]", id="json-list-at-the-top"),
            pytest.param("yaml", "a: [unclosed", id="yaml"),
            pytest.param("yaml", "- a\n- b\n", id="yaml-list-at-the-top"),
            pytest.param("toml", "a = ", id="toml"),
            pytest.param("ini", "no section header\n", id="ini"),
        ],
    )
    def test_an_unreadable_file_is_reported(self, fmt_name: str, text: str) -> None:
        with pytest.raises(ExistingFileError, match=f"^cannot read the existing {fmt_name} file: "):
            read_existing(FORMATS_BY_NAME[fmt_name], text)


def _merge(document: Section, existing: dict[str, Any]) -> tuple[Section, list[str]]:
    warnings: list[str] = []
    return merge_document(document, existing, on_warning=warnings.append), warnings


class TestMergeDocument:
    def test_a_filled_value_is_kept(self) -> None:
        document = Section(children={"port": Leaf(value=80, type_repr="int", doc="HTTP port")})

        merged, warnings = _merge(document, {"port": 8080})

        assert merged.children == {"port": Leaf(value=8080, type_repr="int", doc="HTTP port")}
        assert warnings == []

    @pytest.mark.parametrize("empty", [None, "", "  "])
    def test_an_empty_value_gets_the_current_default(self, empty: Any) -> None:
        document = Section(children={"port": Leaf(value=80, type_repr="int")})

        merged, _ = _merge(document, {"port": empty})

        assert merged.children == {"port": Leaf(value=80, type_repr="int")}

    def test_falsy_values_are_not_empty(self) -> None:
        document = Section(
            children={"debug": Leaf(value=True, type_repr="bool"), "retries": Leaf(value=3, type_repr="int")},
        )

        merged, _ = _merge(document, {"debug": False, "retries": 0})

        assert merged.children == {
            "debug": Leaf(value=False, type_repr="bool"),
            "retries": Leaf(value=0, type_repr="int"),
        }

    def test_a_filled_required_field_stays_required(self) -> None:
        document = Section(children={"host": Required(type_repr="str", doc="Database host")})

        merged, _ = _merge(document, {"host": "db"})

        assert merged.children == {"host": Leaf(value="db", type_repr="str", doc="Database host", required=True)}

    def test_an_empty_required_field_stays_a_placeholder(self) -> None:
        document = Section(children={"host": Required(type_repr="str")})

        merged, _ = _merge(document, {"host": ""})

        assert merged.children == {"host": Required(type_repr="str")}

    def test_a_new_key_is_added(self) -> None:
        document = Section(
            children={"old": Leaf(value=1, type_repr="int"), "new": Leaf(value=2, type_repr="int")},
        )

        merged, _ = _merge(document, {"old": 10})

        assert merged.children == {"old": Leaf(value=10, type_repr="int"), "new": Leaf(value=2, type_repr="int")}

    def test_nested_sections_are_merged_key_by_key(self) -> None:
        document = Section(
            children={
                "db": Section(
                    children={"host": Leaf(value="localhost", type_repr="str"), "port": Leaf(value=1, type_repr="int")},
                ),
            },
        )

        merged, _ = _merge(document, {"db": {"host": "prod"}})

        assert merged.children == {
            "db": Section(
                children={"host": Leaf(value="prod", type_repr="str"), "port": Leaf(value=1, type_repr="int")},
            ),
        }

    def test_a_dict_valued_field_keeps_a_mapping_from_the_file(self) -> None:
        document = Section(children={"labels": Leaf(value={}, type_repr="dict")})

        merged, warnings = _merge(document, {"labels": {"a": "b"}})

        assert merged.children == {"labels": Leaf(value={"a": "b"}, type_repr="dict")}
        assert warnings == []

    @pytest.mark.parametrize("empty", [None, "", [], {}])
    def test_an_empty_key_the_schemas_dropped_is_removed(self, empty: Any) -> None:
        document = Section(children={"kept": Leaf(value=1, type_repr="int")})

        merged, warnings = _merge(document, {"kept": 1, "gone": empty})

        assert merged.children == {"kept": Leaf(value=1, type_repr="int")}
        assert warnings == []

    def test_a_filled_key_the_schemas_dropped_is_kept_with_a_warning(self) -> None:
        document = Section(children={"kept": Leaf(value=1, type_repr="int")})

        merged, warnings = _merge(document, {"kept": 1, "gone": "value"})

        assert merged.children == {"kept": Leaf(value=1, type_repr="int"), "gone": Leaf(value="value", type_repr="")}
        assert warnings == ["gone: no longer produced by the schemas but holds a value — kept"]

    def test_a_dropped_nested_branch_keeps_only_its_filled_keys(self) -> None:
        document = Section(children={"kept": Leaf(value=1, type_repr="int")})

        merged, warnings = _merge(document, {"old": {"a": "", "b": {"c": "x", "d": None}}, "empty": {"e": None}})

        assert merged.children == {
            "kept": Leaf(value=1, type_repr="int"),
            "old": Section(children={"b": Section(children={"c": Leaf(value="x", type_repr="")})}),
        }
        assert warnings == ["old.b.c: no longer produced by the schemas but holds a value — kept"]

    @pytest.mark.parametrize(
        ("value", "warnings"),
        [
            pytest.param("single", ["db: the file holds a single value where the schemas have nested keys — replaced"]),
            pytest.param("", []),
            pytest.param(None, []),
        ],
        ids=["filled", "empty-string", "none"],
    )
    def test_a_scalar_where_the_schemas_have_a_section_is_replaced(self, value: Any, warnings: list[str]) -> None:
        document = Section(children={"db": Section(children={"host": Leaf(value="h", type_repr="str")})})

        merged, got = _merge(document, {"db": value})

        assert merged.children == document.children
        assert got == warnings

    def test_the_order_of_the_schemas_wins_and_extras_come_last(self) -> None:
        document = Section(children={"a": Leaf(value=1, type_repr="int"), "b": Leaf(value=2, type_repr="int")})

        merged, _ = _merge(document, {"extra": "x", "b": 20, "a": 10})

        assert list(merged.children) == ["a", "b", "extra"]
