# Tasks

## 1. The file-list test allows release-please's changelog

- [x] 1.1 In `scripts/tests/test_plugin_hooks.py`, compare the plugin's files with the list after leaving out a
  `CHANGELOG.md` at the plugin's root, and rename the test to say it allows that file. Verify that the test passes on
  `main`'s tree, passes with a `plugins/troupe-rules/CHANGELOG.md` added, and fails with any other unlisted file
  added (for example `plugins/troupe-rules/y` or `plugins/troupe-rules/rules/CHANGELOG.md`). Remove each probe file
  afterwards and confirm `git status` is clean
- [x] 1.2 Run `uv run scripts/check.py` and verify every gate passes

## Workflow follow-up

- Open a draft pull request that closes #33, act on Claude's review of the last push, then mark it ready.
- Archive the change on the branch before merging; merging is the owner's.
- After the merge, check that `check` passes on the release pull request #21 once release-please updates it, comment
  on #33 with the pull request and the archived change, and check its card says Done.
