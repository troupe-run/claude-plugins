# claude-plugins

This repository is troupe-run's Claude Code plugin marketplace, `troupe-run`: the agent skills used to work on
troupe-run, packaged as plugins that each troupe-run repository enables in its `.claude/settings.json`. The catalogue
is `.claude-plugin/marketplace.json`. See [openspec/config.yaml](openspec/config.yaml) for the constraints every change
respects, [README.md](README.md) for setting up and running the check, and the org's
[contributing guide](https://github.com/troupe-run/.github/blob/main/CONTRIBUTING.md), which applies here as in every
troupe-run repository.

## How work happens here

Every change, however small, follows one path.

1. **An issue** says what and why.
2. **An OpenSpec change** says how: `/openspec-propose <name>`, on a branch named exactly `<name>`. Its proposal
   cites the issue. Commit the proposal (`docs(openspec): propose <name>`) before editing any code.
3. **`/openspec-apply-change`** builds it. A task is ticked only when its verification has run and passed.
4. **A draft pull request** closes the issue (`Closes #n`): `gh pr create --draft`. CI's `check` waits until it's
   marked ready.
5. **Claude's review is acted on**, after the review of the last push, by each finding's tier, as
   [development-workflow.md, "Claude's review"](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md#claudes-review)
   says. Once the review of the last push leaves no must-fix or decision open, **mark it ready** (`gh pr ready <n>`).
6. **`/openspec-archive-change`** runs on the branch before merging, so the pull request lands code, tests and specs
   together. Merging is the owner's.
7. **After the merge**, comment on the issue with the pull request and the archived change.

Commits are Conventional Commits (`feat(catalogue): ...`) and every one carries a DCO sign-off: commit with
`git commit -s`, and fix a branch with `git rebase --signoff main`. Never type a `Signed-off-by:` line by hand.
`uv run scripts/check.py` passes before each commit; it's the same check CI runs.

## What goes in this repository

It's public. Nothing personal goes in it: no local paths, machine names, notification preferences or account details.
A tool-specific part, such as an integration with one terminal or editor, is a separate private plugin enabled in a
user's own settings, never a plugin here. Process rules live in each repository's CLAUDE.md and in
troupe-run/infrastructure's workflow doc; a skill points to them rather than repeating them.

A skill is a `SKILL.md` in a directory of the same name, whose frontmatter has `name` and `description`.
`scripts/catalogue.py` holds every key a skill, a plugin entry and a manifest may use. When a plugin needs a field
Claude Code has added, add it there, with a test.

## Guardrails

Once troupe-run/infrastructure delivers the guard here, git hooks and Claude Code hooks enforce the path above, and
[development-workflow.md](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md) lists
every rule. Its files (listed in `.github/guard-delivery.json`) are changed there, never here. When a guardrail
refuses an action:

- **Follow its fix.** Don't look for another route to the same action.
- **If the rule seems wrong for the situation, stop and ask the owner.**

This repository's GitHub settings (rulesets, required checks, labels, Apps) are declared in troupe-run/infrastructure
too. Change them there, by an issue in that repository.
