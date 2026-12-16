# Tasks

## 1. The link and the config line

- [ ] 1.1 Make the link with `ln -s ../../.agents/skills/openspec .claude/skills/openspec`, and verify that `readlink
  .claude/skills/openspec` prints `../../.agents/skills/openspec` and that, once staged, `git ls-files -s
  .claude/skills/openspec` shows mode `120000`
- [ ] 1.2 Add `skillsScope: project` to `openspec/config.yaml`, after `schema:`, and verify that `git diff
  openspec/config.yaml` adds that one line and changes nothing else

## 2. Verification

- [ ] 2.1 Run `npx --yes @fission-ai/openspec@2.4.1 update --dry-run --json` and verify that it reports `"asks":
  false` and no change. If it reports anything else, stop and tell the coordinator
- [ ] 2.2 Run `npx --yes @fission-ai/openspec@2.4.1 validate --all --strict` and verify that every item passes
- [ ] 2.3 Verify that the guard's `skill-links` rule finds the link: `skill_links` on a commit with the link returns
  no refusal and no "pending" note for `.claude/skills/openspec`, while on `origin/main` it notes it as pending
- [ ] 2.4 Run `uv run scripts/check.py` and verify that it passes

## Workflow follow-up

- Open a draft pull request that closes #13, act on Claude's review of the last push, and mark it ready.
- Archive the change on the branch before merging.
- After the merge, tell the coordinator that #13 has landed, so infrastructure#579 can remove the pending exception.
