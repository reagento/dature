"""Tests for the static expression resolver used by discovery and importing."""

import ast
from dataclasses import dataclass, field
from types import ModuleType

import pytest

import dature
from dature import Absolute, F
from dature.field_path import FieldPath
from dature.generation.resolver import MISSING, Resolver, module_qualname


@dataclass
class Db:
    host: str = "localhost"


@dataclass
class Settings:
    app_name: str = "demo"
    db: Db = field(default_factory=Db)


NS = ModuleType("demo")
NS.__dict__.update(
    {
        "F": F,
        "Absolute": Absolute,
        "dature": dature,
        "Settings": Settings,
        "Db": Db,
        "PREFIX": "app",
        "MARK": "m",
        "ABS": Absolute("ROOT"),
        "STYLES": {"a": "b"},
    }
)


def _expr(source: str) -> ast.expr:
    return ast.parse(source, mode="eval").body


class TestModuleQualname:
    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            pytest.param("load", "load", id="name"),
            pytest.param("dature.load", "dature.load", id="dotted"),
            pytest.param("a.b.c", "a.b.c", id="deep-chain"),
            pytest.param("f(x)", None, id="call"),
            pytest.param("'x'", None, id="constant"),
            pytest.param("F[Settings]", None, id="subscript"),
            pytest.param("(a + b).c", None, id="non-name-root"),
        ],
    )
    def test_renders_dotted_names_only(self, source: str, expected: str | None) -> None:
        assert module_qualname(_expr(source)) == expected


class TestLookup:
    def test_finds_a_nested_attribute(self) -> None:
        resolver = Resolver(NS, filename="demo.py")

        assert resolver.lookup("dature.load") is dature.load

    @pytest.mark.parametrize(
        "qualname",
        [
            pytest.param("missing", id="absent"),
            pytest.param("dature.missing", id="absent-nested"),
        ],
    )
    def test_missing_names_are_reported(self, qualname: str) -> None:
        resolver = Resolver(NS, filename="demo.py")

        assert resolver.lookup(qualname) is MISSING

    def test_without_a_module_everything_is_missing(self) -> None:
        resolver = Resolver(None, filename="demo.py")

        assert resolver.lookup("load") is MISSING


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("'app'", "app", id="string"),
        pytest.param("42", 42, id="int"),
        pytest.param("True", True, id="bool"),
        pytest.param("None", None, id="none"),
        pytest.param("PREFIX", "app", id="module-name"),
        pytest.param("ABS", Absolute("ROOT"), id="module-object"),
        pytest.param("dature.Absolute", Absolute, id="dotted-module-attribute"),
        pytest.param("{'a': 1}", {"a": 1}, id="dict"),
        pytest.param("{MARK: 2}", {"m": 2}, id="dict-resolved-key"),
        pytest.param("['a', 1]", ["a", 1], id="list"),
        pytest.param("('a', 1)", ("a", 1), id="tuple"),
        pytest.param("Absolute('ROOT')", Absolute("ROOT"), id="absolute"),
        pytest.param("dature.field_path.Absolute('ROOT')", Absolute("ROOT"), id="absolute-dotted"),
        pytest.param("F[Settings]", FieldPath(owner=Settings, parts=()), id="field-path-root"),
        pytest.param("F[Settings].app_name", FieldPath(owner=Settings, parts=("app_name",)), id="field-path"),
        pytest.param("F[Settings].db.host", FieldPath(owner=Settings, parts=("db", "host")), id="field-path-nested"),
        pytest.param(
            "dature.F[Settings].app_name", FieldPath(owner=Settings, parts=("app_name",)), id="field-path-dotted"
        ),
        pytest.param("STYLES", {"a": "b"}, id="structured-name"),
    ],
)
class TestResolve:
    def test_resolvable_expressions(self, source: str, expected: object) -> None:
        resolver = Resolver(NS, filename="demo.py")

        assert resolver.evaluate(_expr(source)) == (True, expected)
        assert resolver.warnings == []


@pytest.mark.parametrize(
    ("source", "description"),
    [
        pytest.param("UNKNOWN", "UNKNOWN", id="unknown-name"),
        pytest.param("MOD.add", "MOD.add", id="unknown-attribute"),
        pytest.param("len('ab')", "call to len", id="foreign-call"),
        pytest.param("Absolute()", "call to Absolute", id="absolute-without-argument"),
        pytest.param("ABS.copy()", "call to ABS.copy", id="call-on-a-module-object"),
        pytest.param("Other[Settings]", "subscript", id="not-the-F-factory"),
        pytest.param("{**STYLES}", "dict unpacking", id="dict-unpacking"),
    ],
)
def test_unresolvable_expressions_report_a_warning(source: str, description: str) -> None:
    resolver = Resolver(NS, filename="demo.py")
    node = _expr(source)

    assert resolver.evaluate(node) == (False, None)
    expected = f"demo.py:{node.lineno}: cannot resolve {description} statically — ignoring it"
    assert expected in resolver.warnings


def test_an_unresolvable_attribute_chain_is_reported_once() -> None:
    resolver = Resolver(NS, filename="demo.py")
    node = _expr("MOD.add")

    assert resolver.evaluate(node) == (False, None)
    assert resolver.warnings == [f"demo.py:{node.lineno}: cannot resolve MOD.add statically — ignoring it"]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("{'a': UNKNOWN}", id="dict-with-unknown-value"),
        pytest.param("[UNKNOWN]", id="list-with-unknown-element"),
    ],
)
def test_a_container_with_an_unresolvable_element_is_not_ok(source: str) -> None:
    """The warning names the element, not the container, so the container stays silent."""
    resolver = Resolver(NS, filename="demo.py")
    node = _expr(source)

    assert resolver.evaluate(node) == (False, None)
    assert resolver.warnings == [f"demo.py:{node.lineno}: cannot resolve UNKNOWN statically — ignoring it"]


def test_unknown_field_path_owner_is_reported() -> None:
    """The owner is missing from the namespace; the subscript still names an ``F[...]`` path."""
    resolver = Resolver(NS, filename="demo.py")
    node = _expr("F[Missing].app_name")

    assert resolver.evaluate(node) == (False, None)
    assert resolver.warnings == [f"demo.py:{node.lineno}: cannot resolve Missing statically — ignoring it"]


def test_without_a_module_names_do_not_resolve() -> None:
    resolver = Resolver(None, filename="demo.py")

    assert resolver.evaluate(_expr("PREFIX")) == (False, None)
    assert resolver.warnings == ["demo.py:1: cannot resolve PREFIX statically — ignoring it"]


def test_warn_pins_the_filename_and_line() -> None:
    resolver = Resolver(NS, filename="path/to/mod.py")
    node = _expr("'x'")

    resolver.warn(node, "custom message")

    assert resolver.warnings == ["path/to/mod.py:1: custom message"]
