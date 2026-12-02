"""Tests for recognising the dature entry points.

Every case runs through a resolver backed by a real module namespace, because
that is the only thing that tells ``load``-the-dature-function apart from
``load``-the-``json``-function: the callee is looked up, not matched by name.
"""

import ast
from dataclasses import dataclass
from types import ModuleType

import pytest

import dature
from dature import Dature, Loader
from dature.generation.entry_points import is_decorator_load, is_function_load
from dature.generation.resolver import Resolver


@dataclass
class Settings:
    port: int = 80


def _namespace(source: str, name: str = "mod") -> ModuleType:
    """Execute *source* as a real module, so its namespace can be resolved."""
    module = ModuleType(name)
    exec(compile(source, f"<{name}>", "exec"), module.__dict__)  # noqa: S102 — test fixture source
    return module


def _call(source: str) -> ast.Call:
    """Parse *source* and return the first call expression in it."""
    node = ast.parse(source).body[0]
    assert isinstance(node, ast.Expr)
    call = node.value
    assert isinstance(call, ast.Call)
    return call


_PRELUDE = (
    "import dature.main\n"
    "import json\n"
    "from dataclasses import dataclass\n"
    "from dature import Dature, JsonSource, Loader, load\n"
    "from dature import load as dl\n"
    "from json import load as json_load\n"
    "\n"
    "@dataclass\n"
    "class Settings:\n"
    "    port: int = 80\n"
    "\n"
    "conf = Dature()\n"
    "store = object()\n"
)


@pytest.fixture
def dature_module() -> ModuleType:
    """A module importing dature by name and through a few aliases."""
    return _namespace(_PRELUDE)


@pytest.fixture
def shadowing_module() -> ModuleType:
    """A module whose own helper is called ``load`` — it must not shadow dature's."""
    return _namespace(_PRELUDE + "\n\ndef own_load(*args, schema=None):\n    return schema\n")


_TRUE_FUNCS = [
    pytest.param("load(JsonSource(file='c.json'), schema=Settings)", id="from-import"),
    pytest.param("dature.main.load(JsonSource(file='c.json'), schema=Settings)", id="dotted"),
    pytest.param("dl(JsonSource(file='c.json'), schema=Settings)", id="alias"),
    pytest.param("Loader(JsonSource(file='c.json'), schema=Settings)", id="loader"),
    pytest.param("conf.load(JsonSource(file='c.json'), schema=Settings)", id="dature-method-load"),
    pytest.param("conf.loader(JsonSource(file='c.json'), schema=Settings)", id="dature-method-loader"),
]

_FALSE_FUNCS = [
    pytest.param("json.load(file, schema=Settings)", id="json-module-attribute"),
    pytest.param("json_load(file, schema=Settings)", id="json-from-import"),
    pytest.param("load(JsonSource(file='c.json'))", id="no-schema"),
    pytest.param("store.load(JsonSource(file='c.json'), schema=Settings)", id="foreign-receiver"),
    pytest.param("Loader(JsonSource(file='c.json'))", id="loader-without-schema"),
]

_FOREIGN_FUNCS = [
    pytest.param("json.load(file, schema=Settings)", id="json-module-attribute"),
    pytest.param("json_load(file, schema=Settings)", id="json-from-import"),
]


class TestIsFunctionLoad:
    @pytest.mark.parametrize("source", _TRUE_FUNCS)
    def test_dature_calls_are_recognised(self, dature_module: ModuleType, source: str) -> None:
        resolver = Resolver(dature_module, filename="mod.py")

        assert is_function_load(_call(source), resolver) is True

    @pytest.mark.parametrize("source", _FALSE_FUNCS)
    def test_other_calls_are_not(self, dature_module: ModuleType, source: str) -> None:
        resolver = Resolver(dature_module, filename="mod.py")

        assert is_function_load(_call(source), resolver) is False


class TestUnresolvedReceiver:
    """A receiver created inside the scanned function cannot be resolved; ``schema=`` narrows it."""

    def test_method_on_an_unknown_name_is_accepted(self) -> None:
        module = _namespace("from dataclasses import dataclass\n@dataclass\nclass Settings:\n    port: int = 80\n")
        resolver = Resolver(module, filename="mod.py")
        call = _call("conf.load(JsonSource(file='c.json'), schema=Settings)")

        assert is_function_load(call, resolver) is True

    def test_attribute_chain_is_not_treated_as_a_method(self) -> None:
        module = _namespace("from dataclasses import dataclass\n@dataclass\nclass Settings:\n    port: int = 80\n")
        resolver = Resolver(module, filename="mod.py")
        call = _call("conf.to_dict(schema=Settings)")

        assert is_function_load(call, resolver) is False


class TestForeignLoad:
    """``json.load`` is the canonical false positive: same name, different function."""

    @pytest.mark.parametrize("source", _FOREIGN_FUNCS)
    def test_json_load_is_not_a_dature_entry_point(self, dature_module: ModuleType, source: str) -> None:
        resolver = Resolver(dature_module, filename="mod.py")

        assert is_function_load(_call(source), resolver) is False

    def test_a_project_own_load_helper_is_not_a_dature_entry_point(self) -> None:
        module = _namespace(_PRELUDE)
        module.load = lambda *_args, schema=None: schema
        resolver = Resolver(module, filename="mod.py")
        call = _call("load(JsonSource(file='c.json'), schema=Settings)")

        assert is_function_load(call, resolver) is False


class TestIsDecoratorLoad:
    @pytest.mark.parametrize(
        "source",
        [
            pytest.param("@load(JsonSource(file='c.json'))", id="from-import"),
            pytest.param("@dature.main.load(JsonSource(file='c.json'))", id="dotted"),
            pytest.param("@dl(JsonSource(file='c.json'))", id="alias"),
            pytest.param("@Loader.as_decorator(JsonSource(file='c.json'))", id="loader"),
            pytest.param("@conf.load(JsonSource(file='c.json'))", id="dature-method"),
        ],
    )
    def test_dature_decorators_are_recognised(self, dature_module: ModuleType, source: str) -> None:
        node = ast.parse(f"{source}\nclass Settings:\n    pass\n").body[0]
        assert isinstance(node, ast.ClassDef)
        resolver = Resolver(dature_module, filename="mod.py")

        assert is_decorator_load(node.decorator_list[0], resolver) is True

    @pytest.mark.parametrize(
        "source",
        [
            pytest.param("@json_load(file)", id="json"),
            pytest.param("@load(schema=Settings)", id="with-schema-keyword"),
            pytest.param("@store.load(JsonSource(file='c.json'))", id="foreign-receiver"),
            pytest.param("@other", id="plain-name"),
            pytest.param("@other()", id="plain-call"),
        ],
    )
    def test_other_decorators_are_not(self, dature_module: ModuleType, source: str) -> None:
        node = ast.parse(f"{source}\nclass Settings:\n    pass\n").body[0]
        assert isinstance(node, ast.ClassDef)
        resolver = Resolver(dature_module, filename="mod.py")

        assert is_decorator_load(node.decorator_list[0], resolver) is False


class TestPublicIdentities:
    """``is_load_entry`` compares against the objects these names resolve to."""

    @pytest.mark.parametrize(
        ("qualname", "expected"),
        [
            pytest.param("load", dature.load, id="load"),
            pytest.param("dature.main.load", dature.load, id="dature.main.load"),
            pytest.param("Loader", Loader, id="Loader"),
            pytest.param("Loader.as_decorator", Loader.as_decorator, id="Loader.as_decorator"),
        ],
    )
    def test_dature_public_names(self, qualname: str, expected: object) -> None:
        resolver = Resolver(_namespace(_PRELUDE), filename="mod.py")

        assert resolver.lookup(qualname) is expected

    def test_a_dature_instance_is_what_identifies_its_methods(self) -> None:
        module = _namespace(_PRELUDE)

        assert isinstance(module.conf, Dature)
