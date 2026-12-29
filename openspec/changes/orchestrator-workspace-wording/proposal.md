# Proposal

## Why

The orchestrator skill says of the workspace, the folder it runs in, that "It isn't a repository" (#36). That's no
longer true for troupe-run, whose workspace is now its own repository, troupe-run/workspace, which ignores the clones
inside it. Other people's workspaces may or may not be repositories. What matters to the orchestrator is that the
workspace isn't one of the repositories it coordinates.

## What Changes

- `orchestrator` skill, "The workspace": it says the workspace may itself be a repository, but isn't one of the
  repositories the orchestrator coordinates, and that its `CLAUDE.md` says how the workspace itself is changed as well
  as where things are.
- The troupe-coordination README's description of `orchestrator` makes the same assumption ("not a repository"), and
  gets the same correction.

The `worker` skill, the contract and its event table were checked and don't assume it either way. This is wording only:
nothing the orchestrator does changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. No spec says whether the workspace is a repository, and no behaviour changes, so the change sets
`skip_specs: true`.

## Impact

- `plugins/troupe-coordination/skills/orchestrator/SKILL.md` and `plugins/troupe-coordination/README.md`. The
  plugin's next release notes the change under Documentation.
