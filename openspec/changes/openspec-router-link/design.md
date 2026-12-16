# Design

## Context

See proposal.md for why. The six existing `.claude/skills/openspec-*` entries are relative symlinks to
`../../.agents/skills/<name>`, stored by git as mode `120000`. The delivered guard (`scripts/guard.py`, `skill_links`)
reads git's tree. For every `.agents/skills/<name>/SKILL.md` it requires a symlink at `.claude/skills/<name>` whose
target is exactly `../../.agents/skills/<name>`. Today it notes `openspec` as pending.

## Goals / Non-Goals

**Goals:**
- The link and the config line, exactly as `openspec init --scope project --tools claude` at 2.4.1 would leave them.

**Non-Goals:**
- Changing `scripts/guard.py`, `SKILL_LINKS_PENDING` or any delivered file. They're delivered from
  troupe-run/infrastructure, and infrastructure#579 empties the exception.
- Widening the catalogue spec's "OpenSpec's generated skills" scenario, or its test, from `openspec-*` to the router.
  The scenario stays true, and the router is already validated as an ordinary skill.
- Anything else `openspec update` might want. If its dry run reports more than this, the work stops and goes back to
  the coordinator.

## Decisions

- **Make the link with `ln -s ../../.agents/skills/openspec .claude/skills/openspec`.** A relative target is what
  the guard compares byte for byte, and what the six existing links use. An absolute link, or a copied directory,
  would fail the rule.
- **Put `skillsScope: project` directly after `schema:`.** That's where `openspec init` writes it. OpenSpec reads the
  key wherever it is, so the placement only keeps the file matching a fresh init.
- **Verify with OpenSpec at the pin, not the 2.4.0 on PATH.** `npx --yes @fission-ai/openspec@2.4.1` runs the version
  `.github/workflows/guard.yml` pins.

## Risks / Trade-offs

- [The dry run wants more than this one link and one line] → stop and tell the coordinator, as the task says. Don't
  widen the change.
- [A link git stores as a plain file, such as on a checkout with `core.symlinks=false`] → check with `git ls-files -s`
  that the entry's mode is `120000` before committing.
