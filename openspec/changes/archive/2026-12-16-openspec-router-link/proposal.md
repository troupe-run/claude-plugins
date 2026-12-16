# Proposal

## Why

troupe-run/infrastructure#577 delivered OpenSpec 2.4.1's skills here, including the new `/openspec` router
(`.agents/skills/openspec/`). Two parts of that setup can't come through the delivery, which writes with GitHub's
Contents API (#13):

- Claude Code finds a skill only through `.claude/skills/<name>`, and the Contents API can't write a symlink. Without
  the link, Claude Code never offers `/openspec`. The delivered guard's `skill-links` rule accepts the missing link
  for now only because `SKILL_LINKS_PENDING` names `openspec`.
- OpenSpec 2.4.1 records where the skills live as `skillsScope: project` in `openspec/config.yaml`. Without that
  line, `openspec update` stops to ask whether to keep the skills in the repository or move them to the global
  directory.

infrastructure#579 removes the pending exception, and checks for `skillsScope: project`, once this repository and its
two siblings (troupe, website) have both.

## What Changes

- A new symlink, `.claude/skills/openspec` → `../../.agents/skills/openspec`, like the six `.claude/skills/openspec-*`
  links already here.
- `openspec/config.yaml` gains one line, `skillsScope: project`, the line `openspec init --scope project --tools
  claude` writes at 2.4.1.

Nothing else changes. The diff is the one #577 measured for this repository.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The catalogue check already validates `.agents/skills/openspec/SKILL.md`. After this change it reaches the
same file through the link as well, and still checks it once. The `skill-links` rule and its exception are specified
in troupe-run/infrastructure, not here. So no requirement here changes, and the change sets `skip_specs: true`.

## Impact

- `.claude/skills/openspec` (new symlink) and `openspec/config.yaml` (one line).
- Claude Code offers `/openspec` in this repository.
- `openspec update` at 2.4.1 runs without asking a question and finds nothing to change.
- The guard's `skill-links` rule finds the link, so infrastructure#579 can empty `SKILL_LINKS_PENDING`.
