# Tasks

## 1. The inline metadata

- [x] 1.1 Change line 2 of `scripts/check.py`, `scripts/openspec_pinned.py` and `scripts/catalogue.py` from
  `# requires-python = ">=3.14"` to `# requires-python = ">=3.15"`, and verify that `git diff --stat` lists only those
  three files, one line each

## 2. Verification

- [x] 2.1 Run `git grep -n '3\.14'` and verify that every hit is in a file listed in `.github/guard-delivery.json` or
  under `openspec/changes/archive/` (or in this change's own artifacts)
- [x] 2.2 Verify that uv picks 3.15 for each script: `uv run --script scripts/<name>.py` with a probe, or
  `uv python find --script scripts/<name>.py`, prints a 3.15 interpreter for all three
- [x] 2.3 Run `uv run scripts/check.py` and verify that it passes

## Workflow follow-up

- Open a draft pull request with "Part of troupe-run/infrastructure#589" and "Closes #16", act on Claude's review of
  the last push, and mark it ready.
- Archive the change on the branch before merging.
- After the merge, check #16 is closed and its card says Done.
