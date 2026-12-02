"""Tests for schema discovery: which dataclasses a project loads, and with what options.

Modules are written to disk and imported for real — the resolver matches
``load``/``Loader`` against the objects in the module's namespace, so a stubbed
namespace would test something other than what runs in a project.
"""

import ast
import textwrap
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from dature.field_path import FieldPath
from dature.generation.discovery import collect_python_files, scan_module_object, scan_source
from dature.generation.importing import import_module_for


@pytest.fixture
def write_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[..., tuple[Path, ModuleType | None]]:
    """Write a module under ``tmp_path`` and return it imported."""
    monkeypatch.syspath_prepend(str(tmp_path))

    def _write(source: str, name: str = "demo") -> tuple[Path, ModuleType | None]:
        path = tmp_path / f"{name}.py"
        path.write_text(source)
        return path, import_module_for(path)

    return _write


def _line_of(source: str, needle: str) -> int:
    return next(number for number, line in enumerate(source.splitlines(), 1) if needle in line)


DECORATOR_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import JsonSource, load


    @dataclass
    class Settings:
        port: int = 80


    @load(JsonSource(file="c.json", prefix="app"))
    @dataclass
    class Wrapped:
        port: int = 80


    @dataclass
    class NotLoaded:
        port: int = 80
""")


class TestDecoratorDiscovery:
    def test_decorator_is_discovered_with_its_source_options(self, write_module) -> None:
        path, module = write_module(DECORATOR_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Wrapped"]
        assert [(s.format_name, s.prefix) for s in result.targets[0].sources] == [("json", "app")]

    def test_a_plain_dataclass_is_not_discovered(self, write_module) -> None:
        path, module = write_module(DECORATOR_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Wrapped"]
        assert [target.schema for target in result.targets] == [module.Wrapped]


FUNCTION_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import EnvSource, load


    @dataclass
    class Settings:
        port: int = 80


    def build():
        return load(EnvSource(prefix="APP_"), schema=Settings)
""")


class TestFunctionModeDiscovery:
    def test_load_call_inside_a_function_is_discovered(self, write_module) -> None:
        path, module = write_module(FUNCTION_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Settings"]
        assert [(s.format_name, s.prefix) for s in result.targets[0].sources] == [("env", "APP_")]

    def test_origin_points_at_the_call_site(self, write_module) -> None:
        path, module = write_module(FUNCTION_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert result.targets[0].origin == f"{path}:{_line_of(FUNCTION_MODULE, 'return load(')}"


DATURE_INSTANCE_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import Dature, JsonSource


    @dataclass
    class Settings:
        port: int = 80


    conf = Dature()


    def build():
        return conf.load(JsonSource(file="c.json"), schema=Settings)
""")


class TestDatureInstanceDiscovery:
    def test_method_form_is_discovered(self, write_module) -> None:
        path, module = write_module(DATURE_INSTANCE_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Settings"]
        assert [s.format_name for s in result.targets[0].sources] == ["json"]


LOADER_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import JsonSource, Loader


    @dataclass
    class Settings:
        port: int = 80


    config = Loader(JsonSource(file="c.json", prefix="app"), schema=Settings)
""")


class TestLoaderDiscovery:
    def test_module_level_loader_is_discovered(self, write_module) -> None:
        path, module = write_module(LOADER_MODULE)

        target = scan_module_object(module.config, origin=f"{path}:config")

        assert target is not None
        assert target.schema.__name__ == "Settings"
        assert [(s.format_name, s.prefix) for s in target.sources] == [("json", "app")]

    def test_a_plain_object_is_not_a_target(self, write_module) -> None:
        _, module = write_module("VALUE = 1\n")

        assert scan_module_object(module.VALUE, origin="demo.py:VALUE") is None


ALIAS_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import F, JsonSource, load


    @dataclass
    class Db:
        host: str = "localhost"


    @dataclass
    class Settings:
        db: Db
        name: str = "x"


    def build():
        return load(
            JsonSource(
                file="c.json",
                prefix="app",
                name_style="lower_camel",
                field_mapping={F[Settings].db.host: "hostname"},
            ),
            schema=Settings,
        )
""")


class TestSourceOptionResolution:
    def test_all_naming_options_are_resolved(self, write_module) -> None:
        path, module = write_module(ALIAS_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        source = result.targets[0].sources[0]
        settings = module.Settings
        assert (source.prefix, source.name_style) == ("app", "lower_camel")
        assert source.field_mapping == {FieldPath(owner=settings, parts=("db", "host")): "hostname"}

    def test_unresolvable_prefix_produces_exact_warnings(self, write_module) -> None:
        source = textwrap.dedent("""\
            from dataclasses import dataclass

            from dature import JsonSource, load


            @dataclass
            class Settings:
                port: int = 80


            def build(prefix):
                return load(JsonSource(file="c.json", prefix=prefix), schema=Settings)
        """)
        path, module = write_module(source)
        line = _line_of(source, "prefix=prefix")

        result = scan_source(path.read_text(), str(path), module)

        assert result.warnings == [
            f"{path}:{line}: cannot resolve prefix statically — ignoring it",
            f"{path}:{line}: could not resolve prefix= for this source — falling back to bare field names",
        ]
        assert result.targets[0].sources[0].prefix is None


class TestUnparseableModule:
    def test_syntax_error_is_reported_not_raised(self) -> None:
        source = "def broken(:\n"
        with pytest.raises(SyntaxError) as excinfo:
            ast.parse(source)
        expected = f"demo.py: could not parse ({excinfo.value.msg})"

        result = scan_source(source, "demo.py", None)

        assert result.targets == []
        assert result.warnings == [expected]


class TestCollectPythonFiles:
    @pytest.fixture
    def tree(self, tmp_path: Path) -> Path:
        """A scan root with one module per directory of interest."""
        for directory in (".venv/lib", "scripts", "tmp_a", "app"):
            (tmp_path / directory).mkdir(parents=True)
            (tmp_path / directory / "mod.py").write_text("")
        return tmp_path

    @pytest.mark.parametrize(
        ("exclude", "expected"),
        [
            ((), ["app/mod.py", "scripts/mod.py", "tmp_a/mod.py"]),
            (("scripts",), ["app/mod.py", "tmp_a/mod.py"]),
            (("tmp*",), ["app/mod.py", "scripts/mod.py"]),
        ],
    )
    def test_exclude_patterns_are_added_to_the_defaults(
        self, tree: Path, exclude: tuple[str, ...], expected: list[str]
    ) -> None:
        found = collect_python_files(tree, exclude=exclude)

        assert [path.relative_to(tree).as_posix() for path in found] == expected

    @pytest.mark.parametrize("directory", ["build/lib", "dist", "node_modules/pkg", "myapp.egg-info"])
    def test_build_artifacts_are_skipped_by_default(self, tmp_path: Path, directory: str) -> None:
        (tmp_path / "app").mkdir()
        (tmp_path / "app" / "mod.py").write_text("")
        (tmp_path / directory).mkdir(parents=True)
        (tmp_path / directory / "mod.py").write_text("")

        found = collect_python_files(tmp_path)

        assert [path.relative_to(tmp_path).as_posix() for path in found] == ["app/mod.py"]

    def test_an_empty_root_finds_nothing(self, tmp_path: Path) -> None:
        assert collect_python_files(tmp_path) == []

    def test_a_root_below_an_excluded_directory_name_is_still_scanned(self, tmp_path: Path) -> None:
        root = tmp_path / "venv" / "project"
        root.mkdir(parents=True)
        (root / "mod.py").write_text("")

        found = collect_python_files(root)

        assert found == [root / "mod.py"]


LOADER_FUNCTION_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass

    from dature import JsonSource, Loader


    @dataclass
    class Settings:
        port: int = 80


    def build():
        return Loader(JsonSource(file="c.json"), schema=Settings)
""")


class TestLoaderCallDiscovery:
    def test_loader_call_inside_a_function_is_discovered(self, write_module) -> None:
        path, module = write_module(LOADER_FUNCTION_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Settings"]


JSON_LOAD_MODULE = textwrap.dedent("""\
    import io
    import json
    from dataclasses import dataclass

    from dature import JsonSource, load


    @dataclass
    class Settings:
        port: int = 80


    DATA = json.load(io.StringIO('{"a": 1}'))

    CONFIG = load(JsonSource(file="missing.json"), schema=Settings)
""")

FROM_JSON_IMPORT_MODULE = textwrap.dedent("""\
    import io
    from dataclasses import dataclass
    from json import load


    @dataclass
    class Settings:
        port: int = 80


    value = load(io.StringIO('{"a": 1}'), schema=Settings)
""")


class TestForeignLoads:
    """``json.load`` shares the name but not the identity, so discovery must skip it."""

    def test_a_json_module_attribute_is_not_discovered(self, write_module) -> None:
        path, module = write_module(JSON_LOAD_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert [target.schema.__name__ for target in result.targets] == ["Settings"]

    def test_a_json_load_imported_by_name_is_not_discovered(self, write_module) -> None:
        path, module = write_module(FROM_JSON_IMPORT_MODULE)

        result = scan_source(path.read_text(), str(path), module)

        assert result.targets == []
        assert result.warnings == []
