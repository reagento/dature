"""End-to-end tests for ``dature skills``."""

import shutil
from pathlib import Path

import pytest

from dature.cli.skills_cmd import SKILLS_DIR

NOTE = "note: these entries point into your Python environment — add them to .gitignore\n"
LINKED = "linked .agents/skills/dature\n"


@pytest.fixture(autouse=True)
def _one_skill(monkeypatch):
    """One skill keeps the expected output short; it is still linked to the real bundled directory."""
    monkeypatch.setattr("dature.cli.skills_cmd.bundled_skills", lambda: ["dature"])


@pytest.fixture
def project(tmp_path):
    path = tmp_path / "project"
    path.mkdir()
    return path


@pytest.fixture
def entry(project):
    """Where ``--target agents`` puts the skill."""
    return project / ".agents" / "skills" / "dature"


@pytest.fixture
def run(run_cli, project):
    """``dature skills <action> --dir <project> --target agents``."""

    def _run(action, *args):
        return run_cli("skills", action, "--dir", str(project), "--target", "agents", *args)

    return _run


def _link(path: Path, target) -> None:
    path.symlink_to(target, target_is_directory=True)


def _other_env(path: Path) -> Path:
    """A ``.../dature/_skills/dature`` directory in another environment."""
    other = path.parent.parent / "venv2" / "dature" / "_skills" / "dature"
    shutil.copytree(SKILLS_DIR / "dature", other)
    return other


class TestInstall:
    def test_links_into_both_targets_by_default(self, run_cli, project):
        result = run_cli("skills", "install", "--dir", str(project))

        assert result == (0, f"{LINKED}linked .claude/skills/dature\n{NOTE}", "")
        for target in (".agents", ".claude"):
            link = project / target / "skills" / "dature"
            assert link.resolve() == (SKILLS_DIR / "dature").resolve()
            assert (link / "SKILL.md").is_file()

    @pytest.mark.parametrize(("target", "other"), [("agents", ".claude"), ("claude", ".agents")])
    def test_target_limits_destination(self, run_cli, project, target, other):
        result = run_cli("skills", "install", "--dir", str(project), "--target", target)

        assert result == (0, f"linked .{target}/skills/dature\n{NOTE}", "")
        assert not (project / other).exists()

    def test_second_run_gives_the_same_result(self, run, entry):
        run("install")

        assert run("install") == (0, f"{LINKED}{NOTE}", "")
        assert entry.resolve() == (SKILLS_DIR / "dature").resolve()

    def test_reports_a_symlink_that_cannot_be_created(self, run, monkeypatch):
        def refuse(*_args, **_kwargs):
            msg = "no rights"
            raise OSError(msg)

        monkeypatch.setattr(Path, "symlink_to", refuse)

        assert run("install") == (1, "", "error: cannot create the symlink .agents/skills/dature: no rights\n")

    def test_reports_a_project_directory_that_is_a_file(self, run_cli, tmp_path):
        not_a_dir = tmp_path / "file"
        not_a_dir.write_text("")

        code, out, err = run_cli("skills", "install", "--dir", str(not_a_dir), "--target", "agents")

        assert (code, out) == (1, "")
        assert err.startswith("error: cannot create .agents/skills: ")

    def test_refuses_to_replace_a_foreign_directory(self, run_cli, project, entry):
        entry.mkdir(parents=True)
        (entry / "SKILL.md").write_text("mine")

        result = run_cli("skills", "install", "--dir", str(project))

        assert result == (
            1,
            "",
            "error: .agents/skills/dature exists and was not installed by dature — move it away or remove it first\n",
        )
        assert (entry / "SKILL.md").read_text() == "mine"
        assert not (project / ".claude").exists()

    def test_points_a_link_from_another_environment_at_this_one(self, run, entry):
        entry.parent.mkdir(parents=True)
        _link(entry, _other_env(entry))

        assert run("install") == (0, f"{LINKED}{NOTE}", "")
        assert entry.resolve() == (SKILLS_DIR / "dature").resolve()

    def test_drops_links_of_skills_no_longer_shipped(self, run, entry):
        entry.parent.mkdir(parents=True)
        _link(entry.parent / "dature-old", "../../gone/dature/_skills/dature-old")

        assert run("install") == (0, f"{LINKED}{NOTE}", "")
        assert not (entry.parent / "dature-old").is_symlink()

    def test_global_uses_the_home_directory(self, run_cli, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        monkeypatch.setenv("USERPROFILE", str(tmp_path))

        result = run_cli("skills", "install", "--global", "--target", "agents")

        assert result == (0, LINKED, "")
        assert (tmp_path / ".agents" / "skills" / "dature" / "SKILL.md").is_file()

    @pytest.mark.parametrize("marker", [".git", "pyproject.toml"])
    def test_default_root_holds_a_project_marker(self, run_cli, project, entry, monkeypatch, marker):
        (project / marker).touch()
        nested = project / "src" / "pkg"
        nested.mkdir(parents=True)
        monkeypatch.chdir(nested)

        result = run_cli("skills", "install", "--target", "agents")

        assert result == (0, f"{LINKED}{NOTE}", "")
        assert entry.is_symlink()

    def test_nearest_project_marker_wins(self, run_cli, project, monkeypatch):
        (project / ".git").touch()
        package = project / "packages" / "app"
        package.mkdir(parents=True)
        (package / "pyproject.toml").touch()
        monkeypatch.chdir(package)

        result = run_cli("skills", "install", "--target", "agents")

        assert result == (0, f"{LINKED}{NOTE}", "")
        assert (package / ".agents" / "skills" / "dature").is_symlink()
        assert not (project / ".agents").exists()

    def test_fails_when_no_project_is_found(self, run_cli, project, monkeypatch):
        monkeypatch.setattr("dature.cli.skills_cmd.PROJECT_MARKERS", ("no-such-marker",))
        monkeypatch.chdir(project)

        code, out, err = run_cli("skills", "install")

        assert (code, out) == (2, "")
        assert err == (
            f"error: no project found above {Path.cwd()} (looked for no-such-marker): "
            "run it from the project directory or pass --dir DIR\n"
        )
        assert not (project / ".agents").exists()

    def test_no_gitignore_note_when_skills_live_inside_the_project(self, run, project, entry, monkeypatch):
        bundled = project / "src" / "dature" / "_skills"
        shutil.copytree(SKILLS_DIR, bundled)
        monkeypatch.setattr("dature.cli.skills_cmd.SKILLS_DIR", bundled)

        assert run("install") == (0, LINKED, "")
        assert entry.readlink() == Path("../../src/dature/_skills/dature")
        assert (entry / "SKILL.md").is_file()


class TestUninstall:
    def test_removes_entries_and_the_directories_it_leaves_empty(self, run_cli, project):
        run_cli("skills", "install", "--dir", str(project))

        result = run_cli("skills", "uninstall", "--dir", str(project))

        assert result == (0, "removed .agents/skills/dature\nremoved .claude/skills/dature\n", "")
        assert not (project / ".agents").exists()
        assert not (project / ".claude").exists()

    def test_keeps_directories_that_hold_other_skills(self, run, entry):
        run("install")
        (entry.parent / "my-skill").mkdir()

        assert run("uninstall") == (0, "removed .agents/skills/dature\n", "")
        assert (entry.parent / "my-skill").is_dir()

    def test_leaves_a_directory_it_did_not_install(self, run, entry):
        entry.mkdir(parents=True)

        assert run("uninstall") == (0, "", "")
        assert entry.is_dir()

    def test_removes_dangling_links(self, run, entry, project):
        entry.parent.mkdir(parents=True)
        _link(entry.parent / "dature-old", "../../gone/dature/_skills/dature-old")

        assert run("uninstall") == (0, "removed .agents/skills/dature-old\n", "")
        assert not (project / ".agents").exists()


@pytest.mark.parametrize(
    ("status", "setup"),
    [
        ("missing", lambda _path: None),
        ("installed", lambda path: _link(path, SKILLS_DIR / "dature")),
        ("dangling", lambda path: _link(path, "../../gone/dature/_skills/dature")),
        ("installed", lambda path: _link(path, _other_env(path))),
        ("foreign", lambda path: path.mkdir()),
    ],
)
def test_list_reports_the_state_of_the_entry(run, entry, status, setup):
    entry.parent.mkdir(parents=True)
    setup(entry)

    assert run("list") == (0, f".agents/skills/dature: {status}\n", "")


def test_list_covers_both_targets_by_default(run_cli, project):
    result = run_cli("skills", "list", "--dir", str(project))

    assert result == (0, ".agents/skills/dature: missing\n.claude/skills/dature: missing\n", "")
