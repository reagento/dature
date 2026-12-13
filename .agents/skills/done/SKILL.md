---
name: done
description: Pre-finish checklist for the dature repository — lint and type checks, tests and the towncrier changelog fragment. Run it before reporting any change as finished.
---

# Pre-finish checklist

Before finishing, make sure these passed **after your last edit**. Do not rerun what already passed in this conversation; run only what is missing or was made stale by an edit.

1. Lint and types: `uv run prek run --all-files`
2. Tests: `uv run pytest -q` (the full suite)
3. Changelog: a change under `src/` needs a new or modified file in `changes/` (`changes/+<slug>.<feature|bugfix|doc|refactor|removal|misc>.md`)

If the public API or the CLI changed, also check that `src/dature/_skills/` still describes it.

Report what passed, what you skipped because it had already passed, and what failed. For a failure show the output and fix it.
