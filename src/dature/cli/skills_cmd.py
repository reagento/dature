import os
import sys
from pathlib import Path

from dature.cli.parsing import CliSkillsArgs, SkillsTarget

SKILLS_DIR = Path(__file__).resolve().parent.parent / "_skills"
PROJECT_MARKERS = (".git", "pyproject.toml")


def _fail(message: str, code: int) -> int:
    print(f"error: {message}", file=sys.stderr)
    return code


def bundled_skills() -> list[str]:
    """Names of the skills shipped inside the package."""
    return sorted(p.name for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file())


def _find_root(start: Path) -> Path | None:
    """Nearest directory at or above *start* that holds ``.git`` or ``pyproject.toml``."""
    return next((c for c in (start, *start.parents) if any((c / m).exists() for m in PROJECT_MARKERS)), None)


def _resolve_root(args: CliSkillsArgs) -> Path | None:
    if args.global_:
        return Path.home()
    if args.dir_:
        return Path(args.dir_).resolve()
    return _find_root(Path.cwd().resolve())


def _is_dature_link(path: Path) -> bool:
    """A symlink to ``.../dature/_skills/<its own name>``, whichever environment it points into."""
    return path.is_symlink() and path.readlink().parts[-3:] == ("dature", "_skills", path.name)


def _dature_links(target: Path) -> list[Path]:
    return sorted(p for p in target.iterdir() if _is_dature_link(p)) if target.is_dir() else []


def _status(path: Path) -> str:
    if _is_dature_link(path):
        return "installed" if path.exists() else "dangling"
    return "foreign" if path.is_symlink() or path.exists() else "missing"


def _install(targets: list[Path], root: Path, names: list[str], *, gitignore_note: bool) -> int:
    foreign = [t / n for t in targets for n in names if _status(t / n) == "foreign"]
    if foreign:
        listing = ", ".join(p.relative_to(root).as_posix() for p in foreign)
        return _fail(f"{listing} exists and was not installed by dature — move it away or remove it first", 1)

    inside_project = SKILLS_DIR.is_relative_to(root)
    for target in targets:
        for link in _dature_links(target):
            link.unlink()  # also drops links of skills that are no longer shipped
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:  # e.g. --dir points at a file
            return _fail(f"cannot create {target.relative_to(root).as_posix()}: {exc}", 1)
        for name in names:
            link = target / name
            shown = link.relative_to(root).as_posix()
            # Inside the project the link is relative, so it stays valid in every clone.
            destination = os.path.relpath(SKILLS_DIR / name, target) if inside_project else SKILLS_DIR / name
            try:
                link.symlink_to(destination, target_is_directory=True)
            except OSError as exc:  # Windows needs Developer Mode or administrator rights for symlinks
                return _fail(f"cannot create the symlink {shown}: {exc}", 1)
            print(f"linked {shown}")

    # Links into the project itself (dature's own checkout) are valid for everyone; the others
    # point into a virtual environment and would dangle for anybody who clones the repository.
    if gitignore_note and not inside_project:
        print("note: these entries point into your Python environment — add them to .gitignore")
    return 0


def _uninstall(targets: list[Path], root: Path) -> int:
    for target in targets:
        for link in _dature_links(target):
            link.unlink()
            print(f"removed {link.relative_to(root).as_posix()}")
        for directory in (target, target.parent):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
    return 0


def cmd_skills(args: CliSkillsArgs) -> int:
    """Run ``dature skills``; returns the process exit code."""
    root = _resolve_root(args)
    if root is None:
        return _fail(
            f"no project found above {Path.cwd()} (looked for {' or '.join(PROJECT_MARKERS)}): "
            "run it from the project directory or pass --dir DIR",
            2,
        )
    targets = [root / target.directory for target in args.target or SkillsTarget]
    names = bundled_skills()

    match args.action:
        case "install":
            return _install(targets, root, names, gitignore_note=not args.global_)
        case "uninstall":
            return _uninstall(targets, root)
        case _:
            for target in targets:
                for name in names:
                    print(f"{(target / name).relative_to(root).as_posix()}: {_status(target / name)}")
            return 0
