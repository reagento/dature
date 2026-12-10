"""Tests for field groups — all-or-nothing validation during merge."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest

from dature import JsonSource, load
from dature.errors import FieldGroupError, FieldGroupViolationError, MergeConflictError
from dature.field_path import F
from dature.merging.field_group import validate_all_field_groups
from dature.merging.predicate import ResolvedFieldGroup

pytestmark = pytest.mark.usefixtures("_no_global_masking")


def _write(path: Path, data: dict[str, object]) -> Path:
    """Write *data* as indented JSON so every leaf field sits on its own line."""
    path.write_text(json.dumps(data, indent=2))
    return path


def _block(file: Path, line: int) -> str:
    """Expected location tree for the field on 1-based *line* of *file*.

    The caret runs from the start of the value to the end of the line, which is how the
    renderer points at a field that has no explicit ``input_value``.
    """
    text = file.read_text().splitlines()[line - 1].strip()
    start = text.rindex(":") + 1
    while text[start] == " ":
        start += 1
    return f"     ├── {text}\n     │   {' ' * start}{'^' * (len(text) - start)}\n     └── FILE '{file}', line {line}"


class TestFieldGroupAllChanged:
    def test_all_fields_changed_last_wins(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote", "port": 9090}')

        @dataclass
        class Config:
            host: str
            port: int

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            strategy="last_wins",
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "remote"
        assert result.port == 9090

    def test_all_fields_changed_first_wins(self, tmp_path: Path):
        first = tmp_path / "first.json"
        first.write_text('{"host": "first-host", "port": 1000}')

        second = tmp_path / "second.json"
        second.write_text('{"host": "second-host", "port": 2000}')

        @dataclass
        class Config:
            host: str
            port: int

        result = load(
            JsonSource(file=first),
            JsonSource(file=second),
            schema=Config,
            strategy="first_wins",
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "first-host"
        assert result.port == 1000


class TestFieldGroupNoneChanged:
    def test_no_fields_changed(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "localhost", "port": 3000}')

        @dataclass
        class Config:
            host: str
            port: int

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "localhost"
        assert result.port == 3000

    def test_source_missing_all_group_fields(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000, "debug": false}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"debug": true}')

        @dataclass
        class Config:
            host: str
            port: int
            debug: bool

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "localhost"
        assert result.port == 3000
        assert result.debug is True


class TestFieldGroupPartialChange:
    def test_partial_change_raises(self, tmp_path: Path):
        defaults = _write(tmp_path / "defaults.json", {"host": "localhost", "port": 3000})
        overrides = _write(tmp_path / "overrides.json", {"host": "remote"})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].host, F[Config].port),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: port\n"
            f"{_block(defaults, 3)}"
        )

    def test_partial_change_field_present_but_equal(self, tmp_path: Path):
        defaults = _write(tmp_path / "defaults.json", {"host": "localhost", "port": 3000})
        overrides = _write(tmp_path / "overrides.json", {"host": "remote", "port": 3000})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].host, F[Config].port),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        # 'port' is present in overrides with the same value, so it is attributed to the
        # source that last set it — defaults — not to the one repeating it.
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: port\n"
            f"{_block(defaults, 3)}"
        )

    def test_partial_change_with_first_wins(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote"}')

        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(FieldGroupError):
            load(
                JsonSource(file=defaults),
                JsonSource(file=overrides),
                schema=Config,
                strategy="first_wins",
                field_groups=((F[Config].host, F[Config].port),),
            )

    def test_partial_change_with_raise_on_conflict(self, tmp_path: Path):
        # When raise_on_conflict and field_groups are both violated,
        # MergeConflictError surfaces first because the strategy performs its
        # conflict pass internally before the loader runs field-group
        # validation. Both errors require user action either way.
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote"}')

        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(MergeConflictError):
            load(
                JsonSource(file=defaults),
                JsonSource(file=overrides),
                schema=Config,
                strategy="raise_on_conflict",
                field_groups=((F[Config].host, F[Config].port),),
            )


class TestFieldGroupAutoExpand:
    def test_auto_expand_nested_dataclass(self, tmp_path: Path):
        defaults = _write(tmp_path / "defaults.json", {"database": {"host": "localhost", "port": 5432}})
        overrides = _write(tmp_path / "overrides.json", {"database": {"host": "remote"}})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].database,),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (database.host, database.port) partially overridden in source 1\n"
            "    changed:   database.host\n"
            f"{_block(overrides, 3)}\n"
            "    unchanged: database.port\n"
            f"{_block(defaults, 4)}"
        )

    def test_auto_expand_all_changed_ok(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"database": {"host": "localhost", "port": 5432}}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"database": {"host": "remote", "port": 3306}}')

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].database,),),
        )

        assert result.database.host == "remote"
        assert result.database.port == 3306


class TestFieldGroupThreeSources:
    def test_three_sources_violation_on_second(self, tmp_path: Path):
        a = _write(tmp_path / "a.json", {"host": "a-host", "port": 1000})
        b = _write(tmp_path / "b.json", {"host": "b-host"})
        c = _write(tmp_path / "c.json", {"host": "c-host", "port": 3000})

        a_meta = JsonSource(file=a)
        b_meta = JsonSource(file=b)
        c_meta = JsonSource(file=c)

        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                a_meta,
                b_meta,
                c_meta,
                schema=Config,
                field_groups=((F[Config].host, F[Config].port),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(b, 2)}\n"
            "    unchanged: port\n"
            f"{_block(a, 3)}"
        )

    def test_three_sources_unchanged_fields_from_different_sources(self, tmp_path: Path):
        # 'user' was last set by b (same value, so no violation there), 'password' only by a —
        # each unchanged field must point at the file that actually provided it.
        a = _write(
            tmp_path / "a.json",
            {"host": "a-host", "port": 1000, "user": "admin", "password": "secret"},
        )
        b = _write(tmp_path / "b.json", {"user": "admin"})
        c = _write(tmp_path / "c.json", {"host": "c-host", "port": 3000})

        @dataclass
        class Config:
            host: str
            port: int
            user: str
            password: str

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                JsonSource(file=a),
                JsonSource(file=b),
                JsonSource(file=c),
                schema=Config,
                field_groups=((F[Config].host, F[Config].port, F[Config].user, F[Config].password),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port, user, password) partially overridden in source 2\n"
            "    changed:   host\n"
            f"{_block(c, 2)}\n"
            "    changed:   port\n"
            f"{_block(c, 3)}\n"
            "    unchanged: user\n"
            f"{_block(b, 2)}\n"
            "    unchanged: password\n"
            f"{_block(a, 5)}"
        )

    def test_three_sources_all_ok(self, tmp_path: Path):
        a = tmp_path / "a.json"
        a.write_text('{"host": "a-host", "port": 1000}')

        b = tmp_path / "b.json"
        b.write_text('{"host": "b-host", "port": 2000}')

        c = tmp_path / "c.json"
        c.write_text('{"host": "c-host", "port": 3000}')

        @dataclass
        class Config:
            host: str
            port: int

        result = load(
            JsonSource(file=a),
            JsonSource(file=b),
            JsonSource(file=c),
            schema=Config,
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "c-host"
        assert result.port == 3000


class TestFieldGroupMultipleGroups:
    def test_one_ok_one_violated(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"host": "localhost", "port": 3000, "user": "admin", "password": "secret"},
        )
        overrides = _write(tmp_path / "overrides.json", {"host": "remote", "port": 9090, "user": "root"})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Config:
            host: str
            port: int
            user: str
            password: str

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=(
                    (F[Config].host, F[Config].port),
                    (F[Config].user, F[Config].password),
                ),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (user, password) partially overridden in source 1\n"
            "    changed:   user\n"
            f"{_block(overrides, 4)}\n"
            "    unchanged: password\n"
            f"{_block(defaults, 5)}"
        )


class TestFieldGroupWithFieldMerges:
    def test_compatible_with_field_merges(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000, "tags": ["a"]}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote", "port": 9090, "tags": ["b"]}')

        @dataclass
        class Config:
            host: str
            port: int
            tags: list[str]

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_merges={F[Config].tags: "append"},
            field_groups=((F[Config].host, F[Config].port),),
        )

        assert result.host == "remote"
        assert result.port == 9090
        assert result.tags == ["a", "b"]


class TestFieldGroupDecorator:
    def test_decorator_with_field_groups(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote", "port": 9090}')

        @load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            field_groups=((F["Config"].host, F["Config"].port),),
        )
        @dataclass
        class Config:
            host: str
            port: int

        config = Config()
        assert config.host == "remote"
        assert config.port == 9090

    def test_decorator_partial_change_raises(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text('{"host": "localhost", "port": 3000}')

        overrides = tmp_path / "overrides.json"
        overrides.write_text('{"host": "remote"}')

        @load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            field_groups=((F["Config"].host, F["Config"].port),),
        )
        @dataclass
        class Config:
            host: str
            port: int

        with pytest.raises(FieldGroupError):
            Config()


class TestFieldGroupErrorFormat:
    def test_error_message_format(self, tmp_path: Path):
        defaults = _write(tmp_path / "defaults.json", {"host": "localhost", "port": 3000, "debug": False})
        overrides = _write(tmp_path / "overrides.json", {"host": "remote", "debug": True})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Config:
            host: str
            port: int
            debug: bool

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].host, F[Config].port),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: port\n"
            f"{_block(defaults, 3)}"
        )

    def test_several_changed_and_several_unchanged_fields(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"host": "localhost", "port": 3000, "user": "admin", "password": "secret"},
        )
        overrides = _write(tmp_path / "overrides.json", {"host": "remote", "port": 9090})

        @dataclass
        class Config:
            host: str
            port: int
            user: str
            password: str

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                JsonSource(file=defaults),
                JsonSource(file=overrides),
                schema=Config,
                field_groups=((F[Config].host, F[Config].port, F[Config].user, F[Config].password),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port, user, password) partially overridden in source 1\n"
            "    changed:   host\n"
            '     ├── "host": "remote",\n'
            "     │           ^^^^^^^^^\n"
            f"     └── FILE '{overrides}', line 2\n"
            "    changed:   port\n"
            '     ├── "port": 9090\n'
            "     │           ^^^^\n"
            f"     └── FILE '{overrides}', line 3\n"
            "    unchanged: user\n"
            '     ├── "user": "admin",\n'
            "     │           ^^^^^^^^\n"
            f"     └── FILE '{defaults}', line 4\n"
            "    unchanged: password\n"
            '     ├── "password": "secret"\n'
            "     │               ^^^^^^^^\n"
            f"     └── FILE '{defaults}', line 5"
        )

    def test_secret_field_value_is_masked_in_location(self, tmp_path: Path):
        defaults = _write(tmp_path / "defaults.json", {"host": "localhost", "password": "hunter2"})
        overrides = _write(tmp_path / "overrides.json", {"host": "remote"})

        @dataclass
        class Config:
            host: str
            password: str

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                JsonSource(file=defaults),
                JsonSource(file=overrides),
                schema=Config,
                masking_mode="secrets_only",
                secret_field_names=("password",),
                field_groups=((F[Config].host, F[Config].password),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, password) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: password\n"
            '     ├── "password": "<REDACTED>"\n'
            "     │               ^^^^^^^^^^^^\n"
            f"     └── FILE '{defaults}', line 3"
        )

    def test_multiple_violations_message(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"host": "localhost", "port": 3000, "user": "admin", "password": "secret"},
        )
        overrides = _write(tmp_path / "overrides.json", {"host": "remote", "user": "root"})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Config:
            host: str
            port: int
            user: str
            password: str

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=(
                    (F[Config].host, F[Config].port),
                    (F[Config].user, F[Config].password),
                ),
            )

        assert str(exc_info.value) == "Config field group errors (2)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port) partially overridden in source 1\n"
            "    changed:   host\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: port\n"
            f"{_block(defaults, 3)}"
        )
        assert str(exc_info.value.exceptions[1]) == (
            "  Field group (user, password) partially overridden in source 1\n"
            "    changed:   user\n"
            f"{_block(overrides, 3)}\n"
            "    unchanged: password\n"
            f"{_block(defaults, 5)}"
        )


class TestFieldGroupMixedExpandAndFlat:
    def test_all_changed_ok(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text(
            '{"database": {"host": "localhost", "port": 5432}, "timeout": 30}',
        )

        overrides = tmp_path / "overrides.json"
        overrides.write_text(
            '{"database": {"host": "remote", "port": 3306}, "timeout": 60}',
        )

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database
            timeout: int

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].database, F[Config].timeout),),
        )

        assert result.database.host == "remote"
        assert result.database.port == 3306
        assert result.timeout == 60

    def test_none_changed_ok(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text(
            '{"database": {"host": "localhost", "port": 5432}, "timeout": 30}',
        )

        overrides = tmp_path / "overrides.json"
        overrides.write_text(
            '{"database": {"host": "localhost", "port": 5432}, "timeout": 30}',
        )

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database
            timeout: int

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].database, F[Config].timeout),),
        )

        assert result.database.host == "localhost"
        assert result.database.port == 5432
        assert result.timeout == 30

    def test_flat_changed_nested_not(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"database": {"host": "localhost", "port": 5432}, "timeout": 30},
        )
        overrides = _write(tmp_path / "overrides.json", {"timeout": 60})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database
            timeout: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].database, F[Config].timeout),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (database.host, database.port, timeout) partially overridden in source 1\n"
            "    changed:   timeout\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: database.host\n"
            f"{_block(defaults, 3)}\n"
            "    unchanged: database.port\n"
            f"{_block(defaults, 4)}"
        )

    def test_nested_partial_flat_not(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"database": {"host": "localhost", "port": 5432}, "timeout": 30},
        )
        overrides = _write(tmp_path / "overrides.json", {"database": {"host": "remote"}})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database
            timeout: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].database, F[Config].timeout),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (database.host, database.port, timeout) partially overridden in source 1\n"
            "    changed:   database.host\n"
            f"{_block(overrides, 3)}\n"
            "    unchanged: database.port\n"
            f"{_block(defaults, 4)}\n"
            "    unchanged: timeout\n"
            f"{_block(defaults, 6)}"
        )

    def test_nested_all_changed_flat_not(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"database": {"host": "localhost", "port": 5432}, "timeout": 30},
        )
        overrides = _write(tmp_path / "overrides.json", {"database": {"host": "remote", "port": 3306}})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Database:
            host: str
            port: int

        @dataclass
        class Config:
            database: Database
            timeout: int

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].database, F[Config].timeout),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (database.host, database.port, timeout) partially overridden in source 1\n"
            "    changed:   database.host\n"
            f"{_block(overrides, 3)}\n"
            "    changed:   database.port\n"
            f"{_block(overrides, 4)}\n"
            "    unchanged: timeout\n"
            f"{_block(defaults, 6)}"
        )


class TestFieldGroupSameFieldNameNested:
    def test_all_changed_ok(self, tmp_path: Path):
        defaults = tmp_path / "defaults.json"
        defaults.write_text(
            '{"user_name": "root-old", "inner": {"user_name": "nested-old"}}',
        )

        overrides = tmp_path / "overrides.json"
        overrides.write_text(
            '{"user_name": "root-new", "inner": {"user_name": "nested-new"}}',
        )

        @dataclass
        class Inner:
            user_name: str

        @dataclass
        class Config:
            user_name: str
            inner: Inner

        result = load(
            JsonSource(file=defaults),
            JsonSource(file=overrides),
            schema=Config,
            field_groups=((F[Config].user_name, F[Config].inner.user_name),),
        )

        assert result.user_name == "root-new"
        assert result.inner.user_name == "nested-new"

    def test_only_root_changed_raises(self, tmp_path: Path):
        defaults = _write(
            tmp_path / "defaults.json",
            {"user_name": "root-old", "inner": {"user_name": "nested-old"}},
        )
        overrides = _write(tmp_path / "overrides.json", {"user_name": "root-new"})

        defaults_meta = JsonSource(file=defaults)
        overrides_meta = JsonSource(file=overrides)

        @dataclass
        class Inner:
            user_name: str

        @dataclass
        class Config:
            user_name: str
            inner: Inner

        with pytest.raises(FieldGroupError) as exc_info:
            load(
                defaults_meta,
                overrides_meta,
                schema=Config,
                field_groups=((F[Config].user_name, F[Config].inner.user_name),),
            )

        assert str(exc_info.value) == "Config field group errors (1)"
        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (user_name, inner.user_name) partially overridden in source 1\n"
            "    changed:   user_name\n"
            f"{_block(overrides, 2)}\n"
            "    unchanged: inner.user_name\n"
            f"{_block(defaults, 4)}"
        )


class TestValidateAllFieldGroupsDirect:
    """Direct unit tests for ``validate_all_field_groups`` without going through ``load()``."""

    _GROUP = (ResolvedFieldGroup(paths=("host", "port")),)
    _REPRS = ("source-0", "source-1", "source-2")

    def test_all_changed_does_not_raise(self):
        # Both group fields change together — no violation.
        assert (
            validate_all_field_groups(
                raw_dicts=[{"host": "a", "port": 1}, {"host": "b", "port": 2}],
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=("source-0", "source-1"),
            )
            is None
        )

    def test_none_changed_does_not_raise(self):
        # Second source repeats the same values — not considered a change, no violation.
        assert (
            validate_all_field_groups(
                raw_dicts=[{"host": "same", "port": 9}, {"host": "same", "port": 9}],
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=("source-0", "source-1"),
            )
            is None
        )

    def test_source_missing_all_group_fields_does_not_raise(self):
        # Second source provides no group fields — "all or nothing" is satisfied (nothing).
        assert (
            validate_all_field_groups(
                raw_dicts=[{"host": "a", "port": 1}, {"debug": True}],
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=("source-0", "source-1"),
            )
            is None
        )

    def test_empty_raw_dicts_does_not_raise(self):
        assert (
            validate_all_field_groups(
                raw_dicts=[],
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=(),
            )
            is None
        )

    def test_partial_change_raises_with_full_violation_detail(self):
        # source-1 changes 'host' but not 'port' — violates atomicity.
        with pytest.raises(FieldGroupError) as exc_info:
            validate_all_field_groups(
                raw_dicts=[{"host": "a", "port": 1}, {"host": "b"}],
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=("source-0", "source-1"),
            )

        assert exc_info.value.dataclass_name == "Config"
        assert len(exc_info.value.exceptions) == 1

        violation = cast("FieldGroupViolationError", exc_info.value.exceptions[0])
        assert violation.source_index == 1
        assert violation.group_fields == ("host", "port")
        assert violation.changed_fields == ("host",)
        assert violation.unchanged_fields == ("port",)
        assert violation.changed_sources == ("source-1",)
        assert violation.unchanged_sources == ("source-0",)

    def test_violation_without_source_ctxs_falls_back_to_source_repr(self):
        # Without per-source contexts there are no locations to render, so each column keeps the
        # compact "(from source ...)" form, comma-joined on one line.
        with pytest.raises(FieldGroupError) as exc_info:
            validate_all_field_groups(
                raw_dicts=[{"host": "a", "port": 1, "user": "u"}, {"host": "b"}],
                field_group_paths=(ResolvedFieldGroup(paths=("host", "port", "user")),),
                dataclass_name="Config",
                source_reprs=("source-0", "source-1"),
            )

        assert str(exc_info.value.exceptions[0]) == (
            "  Field group (host, port, user) partially overridden in source 1\n"
            "    changed:   host (from source source-1)\n"
            "    unchanged: port (from source source-0), user (from source source-0)"
        )

    @pytest.mark.parametrize(
        ("raw_dicts", "violating_source_index", "unchanged_source_repr"),
        [
            # source-1 partially overrides; 'port' was last set by source-0.
            ([{"host": "a", "port": 1}, {"host": "b"}, {"host": "c", "port": 3}], 1, "source-0"),
            # source-2 partially overrides; 'port' was last set by source-1.
            ([{"host": "a", "port": 1}, {"host": "b", "port": 2}, {"host": "c"}], 2, "source-1"),
        ],
    )
    def test_three_source_step_wise_attribution(self, raw_dicts, violating_source_index, unchanged_source_repr):
        with pytest.raises(FieldGroupError) as exc_info:
            validate_all_field_groups(
                raw_dicts=raw_dicts,
                field_group_paths=self._GROUP,
                dataclass_name="Config",
                source_reprs=self._REPRS,
            )

        assert len(exc_info.value.exceptions) == 1
        violation = cast("FieldGroupViolationError", exc_info.value.exceptions[0])
        assert violation.source_index == violating_source_index
        assert violation.group_fields == ("host", "port")
        assert violation.changed_fields == ("host",)
        assert violation.unchanged_fields == ("port",)
        assert violation.unchanged_sources == (unchanged_source_repr,)
