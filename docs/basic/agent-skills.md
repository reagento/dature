---
description: >-
  dature ships agent skills for AI coding assistants (Claude Code, Codex, Gemini CLI, Copilot, OpenCode): install them into a project or your home directory with dature skills install.
---

# Agent Skills

dature bundles three [Agent Skills](https://agentskills.io) — folders with a `SKILL.md` that an AI coding assistant loads when a task matches. They teach the assistant how to use dature correctly instead of guessing from memory.

| Skill | The assistant uses it when |
|-------|----------------------------|
| `dature` | you write or change configuration: schema, sources, merging, naming, validation, secrets, reloading |
| `dature-debug` | a load fails, a value is missing or comes from the wrong source, or everything shows as `<REDACTED>` |
| `dature-migrate` | you move a project from pydantic-settings, Dynaconf, Hydra, python-decouple or raw `os.environ` |

The skills live inside the package, so they always match the installed version of dature.

## Install

`pip install` cannot run code, so installing the library does not touch your project. One command does it:

```bash
dature skills install
```

By default it works in the nearest directory above the current one that holds `.git` or `pyproject.toml`, and links the skills into two places:

| Directory | Read by |
|-----------|---------|
| `.agents/skills/` | the cross-client convention: Codex, Gemini CLI, GitHub Copilot, OpenCode and others |
| `.claude/skills/` | Claude Code |

```text
linked .agents/skills/dature
linked .agents/skills/dature-debug
linked .agents/skills/dature-migrate
linked .claude/skills/dature
linked .claude/skills/dature-debug
linked .claude/skills/dature-migrate
note: these entries point into your Python environment — add them to .gitignore
```

The entries are symlinks into the installed package. Add them to `.gitignore` — they point into your virtual environment, so each person runs `dature skills install` once (a good line for a README or a `make setup` target). When the package itself sits inside the project (a checkout of dature, or a vendored copy), the links are relative (`../../src/dature/_skills/dature`), the note is not printed and the entries can be committed: they stay valid in every clone.

| Flag | Effect |
|------|--------|
| `--global` | use your home directory (`~/.agents/skills`, `~/.claude/skills`) instead of a project |
| `--target agents` / `--target claude` | write to one directory only; repeatable |
| `--dir DIR` | project directory; needed only when no `.git` or `pyproject.toml` is found above the current directory — then the command stops with an error that says so, instead of writing into an arbitrary folder |

Symlinks need Developer Mode or administrator rights on Windows; without them `install` stops with an error that says so.

## Upgrade and remove

- **Upgrade dature** — nothing to do: the links point into the package, so the skills update with it. After moving to another virtual environment, run `dature skills install` again to point the links at it.
- **Check the state** — `dature skills list` prints one line per entry: `installed`, `missing`, `dangling` (the package is gone) or `foreign` (an entry dature did not create).
- **Remove** — `dature skills uninstall` (same `--global`/`--target`/`--dir` flags) deletes every link dature created in those directories, including links of skills that later versions no longer ship, and the directories it leaves empty. Anything dature did not create is left alone.
- **After `pip uninstall dature`** the links dangle. Assistants ignore a skill whose `SKILL.md` cannot be read, so nothing breaks, but run `dature skills uninstall` first to leave no traces — or delete the entries by hand.

dature never overwrites a directory it did not create: `install` stops with exit code `1` and names the entry.

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | done |
| `1` | an entry exists that dature did not install, or a symlink cannot be created |
| `2` | usage error, such as no project directory found (pass `--dir DIR`) |

## Keeping skills trustworthy

Every Python block in the skills is executed by dature's own test suite, and every `dature.<name>` they mention must exist, so a renamed API fails CI instead of silently misleading an assistant.
