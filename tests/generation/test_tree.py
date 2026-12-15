"""Tests for building the value tree a schema describes.

The round-trip cases prove the tree carries values the loader reads back; the
unit cases pin the node kinds, the required markers and the merge behaviour.
"""

import sys
from dataclasses import dataclass, field, make_dataclass
from datetime import date, datetime, time, timedelta
from enum import Enum, IntEnum
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlparse

import pytest

from dature import load
from dature.fields.byte_size import ByteSize
from dature.fields.file_content import FileContent
from dature.fields.payment_card import PaymentCardNumber
from dature.fields.secret_str import SecretStr
from dature.generation.naming import NamingSpec
from dature.generation.tree import Leaf, Required, Section, build_tree, field_doc, merge_trees, type_repr
from dature.type_aliases import URL, Base64UrlBytes, Base64UrlStr
from tests.generation.helpers import CARD_NUMBER, FILE_SOURCES, as_dict, twin_schema, write_document


@dataclass
class Simple:
    name: str = "x"
    count: int = 3


@dataclass
class WithRequired:
    name: str
    count: int = 1


@dataclass
class Holder:
    simple: Simple = field(default_factory=Simple)


@dataclass
class OptionalHolder:
    simple: Simple | None = None


@dataclass
class Recursive:
    child: "Recursive"


@dataclass
class TypedValues:
    delay: timedelta = timedelta(seconds=90)
    ratio: float = 1.5
    tags: list[str] = field(default_factory=lambda: ["a", "b"])
    options: dict[str, int] = field(default_factory=lambda: {"x": 1})
    optional: str | None = None


class Level(Enum):
    LOW = "low"
    HIGH = "high"


class Rank(IntEnum):
    LOW = 1
    HIGH = 2


@dataclass
class Ranked:
    """An int-valued enum: env sources read every value as a string, so only file formats round-trip."""

    rank: Rank = Rank.HIGH


@dataclass
class Special:
    """Every type dature has its own loader for — the dumper must agree with it."""

    blob: bytes = b"hello"
    delay: timedelta = timedelta(seconds=90)
    page: URL = field(default_factory=lambda: urlparse("https://example.com/path?q=1"))
    handle: Base64UrlStr = "hi"
    token: Base64UrlBytes = b"hi"
    secret: SecretStr = field(default_factory=lambda: SecretStr("s3cret"))
    card: PaymentCardNumber = field(default_factory=lambda: PaymentCardNumber(CARD_NUMBER))
    quota: ByteSize = field(default_factory=lambda: ByteSize("10mb"))
    level: Level = Level.HIGH
    moment: datetime = datetime(2020, 1, 1, 1, 2, 3)
    day: date = date(2020, 1, 1)
    at: time = time(1, 2, 3)
    config_path: Path = Path("a/b.txt")
    paths: list[Path] = field(default_factory=lambda: [Path("a"), Path("b")])


class TestValueRoundTrip:
    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml", "env"])
    def test_typed_defaults(self, tmp_path: Path, fmt_name: str) -> None:
        path = write_document(tmp_path, TypedValues, NamingSpec(), fmt_name)
        twin, _ = twin_schema(TypedValues)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path), schema=twin)

        assert as_dict(loaded) == as_dict(TypedValues())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml", "env"])
    def test_loader_specific_types(self, tmp_path: Path, fmt_name: str) -> None:
        path = write_document(tmp_path, Special, NamingSpec(), fmt_name)
        twin, _ = twin_schema(Special)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path), schema=twin)

        assert as_dict(loaded) == as_dict(Special())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml"])
    def test_int_valued_enum(self, tmp_path: Path, fmt_name: str) -> None:
        path = write_document(tmp_path, Ranked, NamingSpec(), fmt_name)
        twin, _ = twin_schema(Ranked)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path), schema=twin)

        assert as_dict(loaded) == as_dict(Ranked())

    @pytest.mark.parametrize("fmt_name", ["json", "yaml", "toml", "env"])
    def test_file_content(self, tmp_path: Path, fmt_name: str) -> None:
        payload = tmp_path / "payload.txt"
        payload.write_text("data")
        schema = make_dataclass(
            "WithFile",
            [("payload", FileContent[str], field(default_factory=lambda: FileContent(payload)))],
        )
        path = write_document(tmp_path, schema, NamingSpec(), fmt_name)
        twin, _ = twin_schema(schema)

        loaded: Any = load(FILE_SOURCES[fmt_name](file=path), schema=twin)

        assert as_dict(loaded) == as_dict(schema())


class TestBuildTree:
    def test_defaults_become_leaves(self) -> None:
        assert build_tree(Simple) == Section(
            children={
                "name": Leaf(value="x", type_repr="str"),
                "count": Leaf(value=3, type_repr="int"),
            },
            schema=Simple,
        )

    def test_a_field_without_a_default_is_required(self) -> None:
        assert build_tree(WithRequired) == Section(
            children={
                "name": Required(type_repr="str"),
                "count": Leaf(value=1, type_repr="int"),
            },
            schema=WithRequired,
        )

    def test_a_nested_default_is_a_section(self) -> None:
        assert build_tree(Holder) == Section(
            children={
                "simple": Section(
                    children={
                        "name": Leaf(value="x", type_repr="str"),
                        "count": Leaf(value=3, type_repr="int"),
                    },
                    schema=Simple,
                ),
            },
            schema=Holder,
        )

    def test_an_optional_nested_default_stays_a_leaf(self) -> None:
        assert build_tree(OptionalHolder) == Section(
            children={"simple": Leaf(value=None, type_repr=f"{Simple.__module__}.Simple | None")},
            schema=OptionalHolder,
        )

    def test_a_required_nested_dataclass_is_a_section(self) -> None:
        @dataclass
        class NeedsSimple:
            simple: Simple

        result = build_tree(NeedsSimple)

        assert result.children["simple"] == Section(
            children={
                "name": Leaf(value="x", type_repr="str"),
                "count": Leaf(value=3, type_repr="int"),
            },
            schema=Simple,
        )

    def test_a_self_referential_schema_stops_at_the_second_level(self) -> None:
        assert build_tree(Recursive) == Section(
            children={"child": Required(type_repr="Recursive")},
            schema=Recursive,
        )

    def test_a_field_not_accepted_by_init_is_skipped(self) -> None:
        @dataclass
        class WithDerived:
            name: str = "x"
            derived: int = field(init=False, default=1)

        assert build_tree(WithDerived) == Section(
            children={"name": Leaf(value="x", type_repr="str")},
            schema=WithDerived,
        )

    @pytest.mark.parametrize(
        ("attribute", "expected"),
        [
            pytest.param("blob", Leaf(value="hello", type_repr="bytes"), id="bytes"),
            pytest.param("delay", Leaf(value="0:01:30", type_repr="timedelta"), id="timedelta"),
            pytest.param("page", Leaf(value="https://example.com/path?q=1", type_repr="URL"), id="url"),
            pytest.param("handle", Leaf(value="aGk=", type_repr="Base64UrlStr"), id="base64-str"),
            pytest.param("secret", Leaf(value="s3cret", type_repr="SecretStr"), id="secret"),
            pytest.param("quota", Leaf(value="10000000", type_repr="ByteSize"), id="byte-size"),
        ],
    )
    def test_values_with_their_own_dumper(self, attribute: str, expected: Leaf) -> None:
        assert build_tree(Special).children[attribute] == expected

    @pytest.mark.parametrize(
        ("attribute", "expected"),
        [
            pytest.param("moment", datetime(2020, 1, 1, 1, 2, 3), id="datetime"),
            pytest.param("day", date(2020, 1, 1), id="date"),
            pytest.param("at", time(1, 2, 3), id="time"),
        ],
    )
    def test_dates_stay_native_for_the_format_writer(self, attribute: str, expected: object) -> None:
        node = build_tree(Special).children[attribute]

        assert isinstance(node, Leaf)
        assert node.value == expected


class TestTypeRepr:
    @pytest.mark.parametrize(
        ("annotation", "expected"),
        [
            pytest.param(int, "int", id="builtin"),
            pytest.param(list[str], "list[str]", id="generic"),
            pytest.param(int | None, "int | None", id="union"),
            pytest.param(Annotated[int, "meta"], "int", id="annotated"),
        ],
    )
    def test_renders_the_annotation(self, annotation: Any, expected: str) -> None:
        assert type_repr(annotation) == expected


@pytest.mark.skipif(sys.version_info < (3, 14), reason="dataclasses.field(doc=...) requires Python 3.14")
class TestFieldDoc:
    def test_a_missing_doc_is_none(self) -> None:
        @dataclass
        class Plain:
            name: str = "x"

        assert field_doc(Plain.__dataclass_fields__["name"]) is None

    def test_a_multiline_doc_collapses_to_one_line(self) -> None:
        @dataclass
        class Documented:
            name: str = field(default="x", doc="first\n   second")

        assert field_doc(Documented.__dataclass_fields__["name"]) == "first second"

    def test_the_doc_reaches_the_leaf(self) -> None:
        @dataclass
        class Documented:
            name: str = field(default="x", doc="what it is")

        node = build_tree(Documented).children["name"]

        assert isinstance(node, Leaf)
        assert node.doc == "what it is"


def _broken_default() -> int:
    return 1 // 0


@dataclass
class BrokenFactory:
    value: int = field(default_factory=_broken_default)


class TestDefaultFailure:
    def test_a_failing_default_factory_names_the_field(self) -> None:
        with pytest.raises(
            ValueError, match=r"^BrokenFactory\.value: cannot build the default value \(ZeroDivisionError: "
        ):
            build_tree(BrokenFactory)


class TestMergeTrees:
    def test_disjoint_keys_are_all_kept(self) -> None:
        first = Section(children={"a": Leaf(value=1, type_repr="int")})
        second = Section(children={"b": Leaf(value=2, type_repr="int")})

        result = merge_trees([(first, "first.py"), (second, "second.py")], on_conflict=_unexpected)

        assert result == Section(
            children={"a": Leaf(value=1, type_repr="int"), "b": Leaf(value=2, type_repr="int")},
        )

    def test_an_identical_key_is_not_a_conflict(self) -> None:
        first = Section(children={"a": Leaf(value=1, type_repr="int")})
        second = Section(children={"a": Leaf(value=1, type_repr="int")})

        result = merge_trees([(first, "first.py"), (second, "second.py")], on_conflict=_unexpected)

        assert result.children == {"a": Leaf(value=1, type_repr="int")}

    def test_the_latter_tree_wins(self) -> None:
        first = Section(children={"a": Leaf(value=1, type_repr="int")})
        second = Section(children={"a": Leaf(value=2, type_repr="int")})
        conflicts: list[tuple[str, str, str]] = []

        result = merge_trees(
            [(first, "first.py"), (second, "second.py")],
            on_conflict=lambda key, one, two: conflicts.append((key, one, two)),
        )

        assert result.children == {"a": Leaf(value=2, type_repr="int")}
        assert conflicts == [("a", "first.py", "second.py")]

    def test_sections_under_the_same_key_are_merged(self) -> None:
        first = Section(children={"db": Section(children={"host": Leaf(value="a", type_repr="str")})})
        second = Section(children={"db": Section(children={"port": Leaf(value=1, type_repr="int")})})

        result = merge_trees([(first, "first.py"), (second, "second.py")], on_conflict=_unexpected)

        assert result.children == {
            "db": Section(
                children={"host": Leaf(value="a", type_repr="str"), "port": Leaf(value=1, type_repr="int")},
            ),
        }

    def test_a_conflict_inside_a_merged_section_names_the_leaf(self) -> None:
        first = Section(children={"db": Section(children={"host": Leaf(value="a", type_repr="str")})})
        second = Section(children={"db": Section(children={"host": Leaf(value="b", type_repr="str")})})
        conflicts: list[tuple[str, str, str]] = []

        result = merge_trees(
            [(first, "first.py"), (second, "second.py")],
            on_conflict=lambda key, one, two: conflicts.append((key, one, two)),
        )

        assert result.children == {"db": Section(children={"host": Leaf(value="b", type_repr="str")})}
        assert conflicts == [("db.host", "first.py", "second.py")]


def _unexpected(key: str, first: str, second: str) -> None:
    msg = f"unexpected conflict for {key!r} between {first} and {second}"
    raise AssertionError(msg)
