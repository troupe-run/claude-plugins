# contributing Specification

## Purpose

What the repository tells a contributor, person or agent, before they change it: the tools to install, the path every
change follows, and the commit rules.

## Requirements

### Requirement: The contributor docs name the tools to install
README.md SHALL say to install uv, git and the GitHub CLI, and Node with the OpenSpec CLI for proposing changes, and that
`uv run scripts/check.py` is the check that runs before every commit and in CI.

#### Scenario: A new contributor sets up
- **WHEN** a contributor follows README.md's set-up steps on a machine with only git
- **THEN** `uv run scripts/check.py` runs to completion

### Requirement: The contributor docs describe the workflow
CLAUDE.md SHALL describe the path every change follows: an issue, an OpenSpec change on a branch named exactly after
the change, a draft pull request, Claude's review acted on, the change archived on the branch, and a merge by the owner.
README.md and CLAUDE.md SHALL link the org's contributing guide and troupe-run/infrastructure's development-workflow
guide rather than restate their rules.

#### Scenario: An agent starts a session
- **WHEN** a coding agent reads CLAUDE.md
- **THEN** it finds the workflow's steps in order, the check to run before each commit, and that a refused action is
  followed by the refusal's fix, not a workaround

### Requirement: Commits are Conventional and signed off
README.md and CLAUDE.md SHALL say that commit messages are Conventional Commits and that every commit carries a DCO
sign-off, added with `git commit -s` or `git rebase --signoff main`, never typed by hand.

#### Scenario: A contributor reads the commit rules
- **WHEN** a contributor reads either file
- **THEN** it says commits are Conventional and signed off with `git commit -s`

### Requirement: Nothing personal is published
CLAUDE.md SHALL say that the repository is public and that nothing personal goes in it: no local paths, machine names,
notification preferences or account details, and no tool-specific plugin.

#### Scenario: An agent adds a skill
- **WHEN** a coding agent reads CLAUDE.md before writing a skill
- **THEN** it finds that local paths and account details don't belong in the repository
