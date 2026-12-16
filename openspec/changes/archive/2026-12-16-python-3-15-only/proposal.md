# Proposal

## Why

The owner decided on 2026-12-16 that Python 3.15 is the one supported version across troupe-run
(troupe-run/infrastructure#589; the rule is docs/tool-versions.md, "Supported Python", in that repository). This
repository's own scripts still ask for 3.14 in their inline script metadata, so `uv run` can pick a 3.14 interpreter
for them, locally and in CI. Issue #16 tracks this repository's part.

## What Changes

- `scripts/check.py`, `scripts/openspec_pinned.py` and `scripts/catalogue.py`: line 2 of each, the PEP 723
  `# requires-python = ">=3.14"`, becomes `# requires-python = ">=3.15"`.

Nothing else changes. Every other `3.14` in the tree is either in a file delivered from troupe-run/infrastructure
(listed in `.github/guard-delivery.json`: `.claude/settings.json`, `.githooks/*`, `.github/workflows/claude-review.yml`,
`guard.yml`, `rerun-capacity.yml`, `scripts/runner_capacity.py`), which infrastructure#589's apply delivers, or in an
archived change, which is history.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No spec names a Python version (the quality-check spec says the check runs on the Python its inline metadata
asks for, which stays true). The change sets `skip_specs: true`.

## Impact

- The three scripts' inline metadata. `uv run scripts/check.py`, locally, in the guard's commit hook and in CI's
  `check` job (which uses the inline metadata, not a pinned version), now runs on 3.15.
- No delivered file changes, so this can land before or after infrastructure#589's delivery.
