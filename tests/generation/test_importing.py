"""Tests for importing a project module without letting its loads get in the way."""

import importlib
import sys
import textwrap
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from dature.generation.importing import import_module_for, import_module_reporting


@pytest.fixture
def write_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str, str], tuple[Path, ModuleType | None]]:
    """Write a module under ``tmp_path`` and return it imported."""
    monkeypatch.syspath_prepend(str(tmp_path))

    def _write(source: str, name: str = "demo") -> tuple[Path, ModuleType | None]:
        path = tmp_path / f"{name}.py"
        path.write_text(source)
        return path, import_module_for(path)

    return _write


FALLBACK_MODULE = textwrap.dedent("""\
    import io
    import json
    from dataclasses import dataclass

    from dature import JsonSource, load


    @dataclass
    class Settings:
        port: int = 80


    DATA = json.load(io.StringIO('{"a": 1}'))

    CONFIG = load(JsonSource(file="missing.json"), schema=Settings)

    AFTER = "kept"
""")


class TestFallbackImport:
    def test_only_dature_loads_are_neutralised(self, write_module) -> None:
        _, module = write_module(FALLBACK_MODULE)
        assert module is not None

        assert module.DATA == {"a": 1}
        assert module.CONFIG is None
        assert module.AFTER == "kept"
        assert module.Settings.port == 80

    def test_a_decorated_class_survives_as_a_dataclass(self, write_module) -> None:
        _, module = write_module(
            textwrap.dedent("""\
                from dataclasses import dataclass

                from dature import JsonSource, load


                @load(JsonSource(file="missing.json"))
                @dataclass
                class Settings:
                    port: int = 80
            """),
        )
        assert module is not None

        assert hasattr(module.Settings, "__dataclass_fields__")
        assert module.Settings.port == 80

    def test_a_failure_unrelated_to_a_load_keeps_what_was_defined(self, write_module) -> None:
        _, module = write_module(
            textwrap.dedent("""\
                BEFORE = 1

                raise RuntimeError("boom")
            """),
        )
        assert module is not None

        assert module.BEFORE == 1
        assert not hasattr(module, "AFTER")

    def test_a_module_that_cannot_be_parsed_is_imported_empty(self, write_module) -> None:
        _, module = write_module("def broken(:\n")

        assert module is not None
        assert not hasattr(module, "Settings")


class TestPackageModule:
    def test_relative_imports_resolve_when_the_name_is_known(self, tmp_path: Path, monkeypatch) -> None:
        package = tmp_path / "pkg"
        package.mkdir()
        (package / "__init__.py").write_text("")
        (package / "other.py").write_text("VALUE = 7\n")
        (package / "mod.py").write_text("from .other import VALUE\n\nport = VALUE\n")
        monkeypatch.syspath_prepend(str(tmp_path))

        module = import_module_for(package / "mod.py", module_name="pkg.mod")

        assert module is not None
        assert module.port == 7

    def test_relative_imports_resolve_for_a_scanned_file(self, tmp_path: Path, monkeypatch) -> None:
        package = tmp_path / "scanned_pkg"
        package.mkdir()
        (package / "__init__.py").write_text("")
        (package / "other.py").write_text("VALUE = 7\n")
        (package / "mod.py").write_text("from .other import VALUE\n\nport = VALUE\n")
        monkeypatch.setattr(sys, "path", list(sys.path))

        module, error = import_module_reporting(package / "mod.py")

        assert error is None
        assert module is not None
        assert module.port == 7
        assert module.__name__ == "scanned_pkg.mod"


SETTINGS_MODULE = textwrap.dedent("""\
    from dataclasses import dataclass


    @dataclass
    class Settings:
        port: int = 80
""")

APP_MODULE = textwrap.dedent("""\
    from dature import JsonSource, load
    from settings import Settings


    def build():
        return load(JsonSource(file="c.json"), schema=Settings)
""")


class TestModuleReuse:
    def test_a_file_imported_by_a_neighbour_is_not_executed_twice(self, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.syspath_prepend(str(tmp_path))
        (tmp_path / "settings.py").write_text(SETTINGS_MODULE)
        (tmp_path / "app.py").write_text(APP_MODULE)

        app_module = import_module_for(tmp_path / "app.py")
        settings_module = import_module_for(tmp_path / "settings.py")

        assert app_module is not None
        assert settings_module is not None
        assert settings_module is sys.modules["settings"]
        assert settings_module.Settings is app_module.Settings

    def test_a_found_module_is_returned_from_sys_modules(self, tmp_path: Path, monkeypatch) -> None:
        monkeypatch.syspath_prepend(str(tmp_path))
        (tmp_path / "alone.py").write_text(SETTINGS_MODULE)

        first = import_module_for(tmp_path / "alone.py")
        second = import_module_for(tmp_path / "alone.py")

        assert first is not None
        assert second is first
        assert sys.modules["alone"] is first


class TestNameCollisions:
    @pytest.mark.parametrize("name", ["logging", "types", "enum"])
    def test_a_file_named_like_a_stdlib_module_does_not_replace_it(self, name: str, tmp_path: Path) -> None:
        stdlib_module = importlib.import_module(name)
        path = tmp_path / f"{name}.py"
        path.write_text("MARK = 1\n")

        module = import_module_for(path)

        assert module is not None
        assert module.MARK == 1
        assert sys.modules[name] is stdlib_module

    def test_two_files_with_the_same_stem_stay_separate(self, tmp_path: Path) -> None:
        (tmp_path / "one").mkdir()
        (tmp_path / "two").mkdir()
        (tmp_path / "one" / "dup_stem.py").write_text("WHO = 'one'\n")
        (tmp_path / "two" / "dup_stem.py").write_text("WHO = 'two'\n")

        first = import_module_for(tmp_path / "one" / "dup_stem.py")
        second = import_module_for(tmp_path / "two" / "dup_stem.py")

        assert first is not None
        assert second is not None
        assert first.WHO == "one"
        assert second.WHO == "two"
        assert sys.modules["dup_stem"] is first


class TestFailureReport:
    @pytest.mark.parametrize(
        ("source", "expected_error"),
        [
            pytest.param("import not_a_real_module_xyz\nVALUE = 1\n", "ModuleNotFoundError", id="missing-import"),
            pytest.param("raise RuntimeError('boom')\n", "RuntimeError: boom", id="runtime-error"),
            pytest.param("raise SystemExit(3)\n", "SystemExit: 3", id="system-exit"),
        ],
    )
    def test_an_unrecoverable_failure_is_reported(self, tmp_path: Path, source: str, expected_error: str) -> None:
        path = tmp_path / "failing_mod.py"
        path.write_text(source)

        module, error = import_module_reporting(path)

        assert module is not None
        assert error is not None
        assert error.startswith(expected_error)

    def test_a_clean_import_reports_no_error(self, tmp_path: Path) -> None:
        path = tmp_path / "clean_mod.py"
        path.write_text("VALUE = 1\n")

        module, error = import_module_reporting(path)

        assert module is not None
        assert module.VALUE == 1
        assert error is None
