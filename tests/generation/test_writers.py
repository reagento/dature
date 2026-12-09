"""Tests for serializing a named tree into each supported config format."""

from dataclasses import dataclass, field
from datetime import datetime, time
from pathlib import Path
from typing import Any

import pytest

from dature import EnvFileSource, Toml10Source, load
from dature.generation.naming import NamingSpec
from dature.generation.tree import Leaf, Required, Section
from dature.generation.writers import (
    FORMATS,
    format_for,
    render_env,
    render_ini,
    render_json,
    render_json5,
    render_markdown,
    render_toml,
    render_yaml,
    supported_formats,
)
from tests.generation.helpers import Db, Settings, as_dict, twin_schema, write_document


@dataclass
class NestedNotLast:
    db: Db = field(default_factory=Db)
    app_name: str = "demo"


class TestFormatFor:
    @pytest.mark.parametrize(
        ("filename", "expected"),
        [
            pytest.param(".env", "env", id="dot-env"),
            pytest.param(".env.local", "env", id="dot-env-suffixed"),
            pytest.param(".env.json", "json", id="dot-env-with-a-format-suffix"),
            pytest.param("out.env", "env", id="env-extension"),
            pytest.param("out.json", "json", id="json"),
            pytest.param("out.JSON", "json", id="json-uppercase"),
            pytest.param("out.json5", "json5", id="json5"),
            pytest.param("out.yaml", "yaml", id="yaml"),
            pytest.param("out.yml", "yaml", id="yml"),
            pytest.param("out.toml", "toml", id="toml"),
            pytest.param("out.ini", "ini", id="ini"),
            pytest.param("out.cfg", "ini", id="cfg"),
            pytest.param("out.md", "markdown", id="md"),
            pytest.param("out.markdown", "markdown", id="markdown"),
            pytest.param("out.txt", None, id="unknown-extension"),
            pytest.param("noext", None, id="no-extension"),
        ],
    )
    def test_picks_the_writer_by_file_name(self, filename: str, expected: str | None) -> None:
        fmt = format_for(filename)

        assert (fmt.name if fmt is not None else None) == expected

    def test_the_dot_env_name_is_checked_before_any_suffix(self) -> None:
        """``.env.local`` has a ``.local`` suffix that no format claims."""
        assert format_for(".env.local") is FORMATS[0]


def test_supported_formats_lists_every_extension() -> None:
    assert supported_formats() == ".env, .envfile, .json, .json5, .yaml, .yml, .toml, .ini, .cfg, .md, .markdown"


class TestRenderMarkdown:
    def test_header_and_a_row_per_field(self) -> None:
        document = Section(
            children={
                "host": Required(type_repr="str", doc="Database host"),
                "port": Leaf(value=5432, type_repr="int"),
                "debug": Leaf(value=False, type_repr="bool"),
            },
        )

        assert render_markdown(document, header=["h"]) == (
            "<!-- h -->\n"
            "\n"
            "| Key | Type | Required | Default | Description |\n"
            "|---|---|---|---|---|\n"
            "| host | str | yes |  | Database host |\n"
            "| port | int | no | 5432 |  |\n"
            "| debug | bool | no | false |  |\n"
        )

    def test_a_filled_required_field_is_still_required(self) -> None:
        document = Section(children={"host": Leaf(value="db", type_repr="str", required=True)})

        assert render_markdown(document, header=[]) == (
            "| Key | Type | Required | Default | Description |\n|---|---|---|---|---|\n| host | str | yes | db |  |\n"
        )

    @pytest.mark.parametrize(
        ("value", "doc", "row"),
        [
            pytest.param("a|b", None, "| k | t | no | a\\|b |  |", id="pipe-in-a-value"),
            pytest.param("a\nb", None, "| k | t | no | a b |  |", id="newline-in-a-value"),
            pytest.param("v", "x | y\nz", "| k | t | no | v | x \\| y z |", id="pipe-and-newline-in-a-doc"),
            pytest.param(None, None, "| k | t | no |  |  |", id="none-is-empty"),
            pytest.param([1, 2], None, "| k | t | no | [1, 2] |  |", id="list-is-json"),
        ],
    )
    def test_cells_are_kept_on_one_row(self, value: Any, doc: str | None, row: str) -> None:
        document = Section(children={"k": Leaf(value=value, type_repr="t", doc=doc)})

        assert render_markdown(document, header=[]).splitlines()[2] == row

    def test_a_nested_section_is_flattened_with_dots(self) -> None:
        document = Section(children={"db": Section(children={"host": Leaf(value="h", type_repr="str")})})

        assert render_markdown(document, header=[]).splitlines()[2:] == ["| db.host | str | no | h |  |"]

    def test_an_empty_document_is_only_the_table_head(self) -> None:
        assert render_markdown(Section(children={}), header=[]) == (
            "| Key | Type | Required | Default | Description |\n|---|---|---|---|---|\n"
        )


class TestRenderEnv:
    def test_header_notes_and_values(self) -> None:
        document = Section(
            children={
                "key": Leaf(value="v", type_repr="str", doc="what it is"),
                "req": Required(type_repr="int"),
            },
        )

        assert render_env(document, header=["h"]) == "# h\n\n# what it is\nkey=v\n\n# required: int\nreq=\n"

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            pytest.param(None, "", id="none"),
            pytest.param(True, "true", id="true"),
            pytest.param(False, "false", id="false"),
            pytest.param({"a": 1}, '{"a": 1}', id="dict"),
            pytest.param([1, 2], "[1, 2]", id="list"),
            pytest.param(3, "3", id="int"),
            pytest.param("a #b", "a #b", id="inner-space-and-hash-are-kept"),
            pytest.param(" padded ", '" padded "', id="edge-whitespace-is-quoted"),
            pytest.param('"q"', '""q""', id="own-double-quotes-are-quoted"),
            pytest.param("'q'", "\"'q'\"", id="own-single-quotes-are-quoted"),
            pytest.param("a\nb", "a\\nb", id="newline-is-written-as-backslash-n"),
            pytest.param("a\r\nb", "a\\r\\nb", id="crlf-is-written-escaped"),
        ],
    )
    def test_values_are_written_as_env_text(self, value: Any, expected: str) -> None:
        document = Section(children={"k": Leaf(value=value, type_repr="t")})

        assert render_env(document, header=[]) == f"k={expected}\n"

    def test_an_empty_document_is_a_single_newline(self) -> None:
        assert render_env(Section(children={}), header=[]) == "\n"

    def test_a_nested_section_is_skipped(self) -> None:
        """Naming flattens an env document; a section left over has no key to write."""
        document = Section(children={"nested": Section(children={"a": Leaf(value=1, type_repr="int")})})

        assert render_env(document, header=[]) == "\n"


class TestRenderJson:
    def test_indented_object_with_nulls(self) -> None:
        document = Section(
            children={
                "a": Leaf(value=datetime(2020, 1, 1, 1, 2, 3), type_repr="datetime"),
                "b": Required(type_repr="int"),
            },
        )

        assert render_json(document, header=["ignored"]) == '{\n  "a": "2020-01-01 01:02:03",\n  "b": null\n}\n'

    def test_non_ascii_is_kept(self) -> None:
        document = Section(children={"k": Leaf(value="привет", type_repr="str")})

        assert render_json(document, header=[]) == '{\n  "k": "привет"\n}\n'

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            pytest.param(float("inf"), '"inf"', id="inf"),
            pytest.param(float("-inf"), '"-inf"', id="minus-inf"),
            pytest.param(float("nan"), '"nan"', id="nan"),
            pytest.param([float("inf"), 1.5], '[\n    "inf",\n    1.5\n  ]', id="inside-a-list"),
        ],
    )
    def test_non_finite_floats_are_written_as_strings(self, value: Any, expected: str) -> None:
        document = Section(children={"k": Leaf(value=value, type_repr="float")})

        assert render_json(document, header=[]) == f'{{\n  "k": {expected}\n}}\n'


class TestRenderJson5:
    def test_header_and_notes_are_comments(self) -> None:
        document = Section(
            children={
                "app": Section(
                    children={
                        "name": Leaf(value="x", type_repr="str", doc="the name"),
                        "port": Required(type_repr="int"),
                    },
                    doc="app section",
                ),
            },
        )

        assert render_json5(document, header=["h1"]) == (
            '{\n  // h1\n  // app section\n  "app": {\n    // the name\n    "name": "x",\n'
            '    // required: int\n    "port": null,\n  },\n}'
        )


class TestRenderYaml:
    def test_header_and_notes_are_comments(self) -> None:
        document = Section(
            children={
                "app": Section(
                    children={
                        "name": Leaf(value="x", type_repr="str", doc="the name"),
                        "port": Required(type_repr="int"),
                    },
                    doc="app section",
                ),
            },
        )

        assert render_yaml(document, header=["h1"]) == (
            "# h1\n# app section\napp:\n  # the name\n  name: x\n  # required: int\n  port:\n"
        )

    def test_a_comment_follows_the_depth_of_its_key(self) -> None:
        """A key two levels down has its comment two levels in, not back at the document root."""
        document = Section(
            children={
                "outer": Section(
                    children={"inner": Section(children={"key": Required(type_repr="int")})},
                ),
            },
        )

        assert render_yaml(document, header=[]) == "outer:\n  inner:\n    # required: int\n    key:\n"

    def test_a_time_is_written_as_a_string(self) -> None:
        """ruamel has no representer for ``time``, so it is written in its ISO form."""
        document = Section(children={"at": Leaf(value=time(1, 2, 3), type_repr="time")})

        assert render_yaml(document, header=[]) == "at: 01:02:03\n"

    def test_a_datetime_is_written_as_a_timestamp(self) -> None:
        document = Section(children={"at": Leaf(value=datetime(2020, 1, 1, 1, 2, 3), type_repr="datetime")})

        assert render_yaml(document, header=[]) == "at: 2020-01-01 01:02:03\n"


class TestRenderToml:
    def test_header_and_notes_are_comments(self) -> None:
        document = Section(
            children={
                "app": Section(
                    children={
                        "name": Leaf(value="x", type_repr="str", doc="the name"),
                        "port": Required(type_repr="int"),
                    },
                    doc="app section",
                ),
            },
        )

        assert render_toml(document, header=["h1"]) == (
            '# h1\n\n# app section\n[app]\n# the name\nname = "x"\n# required: int\nport = ""\n'
        )

    def test_a_required_value_becomes_an_empty_string(self) -> None:
        """TOML has no null; ``TomlSource`` reads an empty string back the same way."""
        document = Section(children={"a": Required(type_repr="int")})

        assert render_toml(document, header=[]) == '# required: int\na = ""\n'

    @pytest.mark.parametrize(
        "default",
        [
            pytest.param("x\n[db]\ny", id="table-header-line"),
            pytest.param("x\nk = 1\ny", id="key-value-line"),
        ],
    )
    def test_lines_of_a_multiline_string_are_not_structure(self, default: str) -> None:
        document = Section(
            children={
                "a": Leaf(value=default, type_repr="str"),
                "k": Required(type_repr="int"),
            },
        )

        assert render_toml(document, header=[]) == f'a = """\n{default}"""\n# required: int\nk = ""\n'


class TestRenderIni:
    def test_header_and_notes_are_comments(self) -> None:
        document = Section(
            children={
                "app": Section(
                    children={
                        "name": Leaf(value="x", type_repr="str", doc="the name"),
                        "Port": Leaf(value=1, type_repr="int"),
                    },
                ),
            },
        )

        assert render_ini(document, header=["h1"]) == "; h1\n\n[app]\n; the name\nname = x\nPort = 1\n"

    def test_a_root_scalar_is_an_error(self) -> None:
        document = Section(children={"name": Leaf(value="x", type_repr="str")})

        with pytest.raises(ValueError, match="INI cannot express root-level keys") as excinfo:
            render_ini(document, header=[])

        assert str(excinfo.value) == (
            "INI cannot express root-level keys: IniSource reads options only from sections. "
            "Add prefix= to the IniSource so the generated file is nested under a section."
        )

    def test_nested_sections_are_joined_with_dots(self) -> None:
        document = Section(
            children={
                "app": Section(
                    children={
                        "db": Section(children={"host": Leaf(value="h", type_repr="str")}),
                        "name": Leaf(value="x", type_repr="str"),
                    },
                ),
            },
        )

        assert render_ini(document, header=[]) == "[app]\nname = x\n\n[app.db]\nhost = h\n"


class TestTableOrder:
    """TOML cannot return to a parent table, so its scalars must precede subsections."""

    def test_toml_keeps_parent_scalars_before_the_child_table(self, tmp_path: Path) -> None:
        path = write_document(tmp_path, NestedNotLast, NamingSpec(), "toml")
        twin, _ = twin_schema(NestedNotLast)

        loaded: Any = load(Toml10Source(file=path), schema=twin)

        assert path.read_text() == 'app_name = "demo"\n\n[db]\nhost = "localhost"\nport = 5432\n'
        assert as_dict(loaded) == as_dict(NestedNotLast())


class TestEnvPrefix:
    """``prefix`` must reach the env output: the loader looks for ``PREFIX + KEY``."""

    @pytest.mark.parametrize("nested_sep", ["__", "::"])
    def test_prefix_is_applied_to_every_key(self, tmp_path: Path, nested_sep: str) -> None:
        spec = NamingSpec(prefix="APP_", flat=True, nested_sep=nested_sep)
        path = write_document(tmp_path, Settings, spec, "env")
        twin, _ = twin_schema(Settings)

        loaded: Any = load(EnvFileSource(file=path, prefix="APP_", nested_sep=nested_sep), schema=twin)

        assert path.read_text() == (
            f"APP_APP_NAME=demo\n\nAPP_DEBUG=false\n\nAPP_DB{nested_sep}HOST=localhost\n\nAPP_DB{nested_sep}PORT=5432\n"
        )
        assert as_dict(loaded) == as_dict(Settings())
