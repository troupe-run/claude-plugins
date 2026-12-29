# Tasks

## 1. Wording

- [x] 1.1 `orchestrator` skill, "The workspace": say the workspace may itself be a repository but isn't one of those
  the orchestrator coordinates, and that its `CLAUDE.md` says where things are and how the workspace itself is changed.
  Verify that `git diff` changes only that paragraph and that its list of what `CLAUDE.md` holds is intact
- [x] 1.2 troupe-coordination README: the same correction in the `orchestrator` bullet. Verify that
  `grep -rnE "(isn't|not) a repository" plugins README.md` finds nothing
- [x] 1.3 Verify that `uv run scripts/check.py` passes

## Workflow follow-up

- Open a draft pull request that closes #36, and act on Claude's review of the last push.
- Archive the change into the last implementation commit, then mark the pull request ready. Merging is the owner's.
- After the merge, check that #36 is closed and its card says Done.
