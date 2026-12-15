import argparse
import sys
from typing import cast

from dature.cli.generate_cmd import cmd_generate_defaults
from dature.cli.inspect_cmd import cmd_inspect
from dature.cli.parsing import CliArgs, SkillsTarget, add_common_args, derive_cli_schema
from dature.cli.skills_cmd import cmd_skills
from dature.cli.validate_cmd import cmd_validate
from dature.field_path import F
from dature.main import load
from dature.sources.argparse_ import ArgparseSource


def _add_generate_defaults_args(parser: argparse.ArgumentParser) -> None:
    """Add ``generate-defaults`` flags.

    Unlike the other subcommands this one needs no ``--schema``: the schemas are
    discovered from the project itself.
    """
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--schema",
        action="append",
        metavar="PATH.py:NAME",
        help="Schema module and attribute to include. Repeatable.",
    )
    group.add_argument(
        "--path",
        metavar="DIR",
        help=(
            "Directory to scan for dature.load() calls. Every module in it is imported, so its top-level "
            "code runs (twice if the first import fails); skip scripts with --exclude."
        ),
    )
    parser.add_argument(
        "--exclude",
        action="append",
        metavar="PATTERN",
        help=(
            "Directory name or glob to skip while scanning --path, in addition to the built-in list "
            "(.venv, __pycache__, site-packages, ...). Repeatable."
        ),
    )
    parser.add_argument(
        "--output",
        required=True,
        metavar="FILE",
        help=(
            "Destination file; the extension selects the format (env, json, json5, yaml, toml, ini, md). "
            "An existing file is updated in place: new keys are added, empty values get the current default, "
            "filled values are kept."
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rewrite the output file from scratch instead of merging into it.",
    )


def _add_skills_args(parser: argparse.ArgumentParser) -> None:
    """Add ``skills`` flags.

    The schema fields are ``global_`` and ``dir_`` (``global`` is a keyword, ``dir`` shadows a
    builtin); the loader trims the trailing underscore, so they read the ``global`` and ``dir``
    keys that argparse produces for ``--global`` and ``--dir``.
    """
    parser.add_argument(
        "action",
        choices=["install", "uninstall", "list"],
        help="install: link the skills into the project; uninstall: remove them; list: show their state.",
    )
    parser.add_argument(
        "--global",
        action="store_true",
        help="Use your home directory (~/.agents/skills, ~/.claude/skills) instead of the project.",
    )
    parser.add_argument(
        "--target",
        action="append",
        choices=list(SkillsTarget),
        help=(
            f"Where to put the skills: '{SkillsTarget.AGENTS}' = {SkillsTarget.AGENTS.directory.as_posix()} "
            f"(Codex, Gemini CLI, Copilot, OpenCode, ...), '{SkillsTarget.CLAUDE}' = "
            f"{SkillsTarget.CLAUDE.directory.as_posix()} (Claude Code). Repeatable; default: both."
        ),
    )
    parser.add_argument(
        "--dir",
        metavar="DIR",
        help=(
            "Project directory. Default: the nearest directory above the current one that holds .git or pyproject.toml."
        ),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dature",
        description="dature CLI: inspect and validate dataclass-based configuration.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect = subparsers.add_parser(
        "inspect",
        help="Print the load report (sources, field origins, merged data).",
    )
    add_common_args(inspect)
    inspect.add_argument(
        "--field",
        default=None,
        metavar="DOTTED.PATH",
        help="Filter origins and merged data by a dotted field path.",
    )
    inspect.add_argument(
        "--format",
        choices=["json", "text", "table"],
        default=None,
        help="Output format (default: json).",
    )

    validate = subparsers.add_parser(
        "validate",
        help="Try loading the schema; exit 0 on success, 1 on validation failure, 2 on usage error.",
    )
    add_common_args(validate)

    generate = subparsers.add_parser(
        "generate-defaults",
        help="Generate a starter config file with schema defaults for every loaded dataclass.",
    )
    _add_generate_defaults_args(generate)

    skills = subparsers.add_parser(
        "skills",
        help="Install, remove or list the agent skills bundled with dature.",
    )
    _add_skills_args(skills)

    return parser


def main() -> int:
    parser = build_parser()
    schema = derive_cli_schema()
    # The subcommand name is ``generate-defaults`` but a Python field cannot be, so the
    # key is mapped onto ``generate_defaults``. This keeps the CLI's own argument parsing
    # dogfooded instead of special-casing the command after the fact.
    source = ArgparseSource(
        parser=parser,
        field_mapping={F[schema].generate_defaults: "generate-defaults"},
    )
    cli_args = cast("CliArgs", load(source, schema=schema))

    if cli_args.inspect is not None:
        return cmd_inspect(cli_args.inspect)
    if cli_args.validate is not None:
        return cmd_validate(cli_args.validate)
    if cli_args.generate_defaults is not None:
        return cmd_generate_defaults(cli_args.generate_defaults)
    if cli_args.skills is not None:
        return cmd_skills(cli_args.skills)
    msg = f"unreachable: unknown command {cli_args.command!r}"
    raise RuntimeError(msg)


if __name__ == "__main__":
    sys.exit(main())
