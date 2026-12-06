# Proposal: the troupe-coordination and troupe-decisions plugins

## Why

The skills used to work on troupe-run (`worker`, `orchestrator`, `discuss-decision`) live in one person's own Claude
configuration, and the coordination skills name one tool (Orca) throughout. Nobody else can use them, and nobody can
review a change to them. troupe-run/infrastructure#489 moves them into this marketplace. The owner's decision there
(2026-12-05) is to split them into two plugins, and to join the skills to any tool through a contract: an event table,
overrides, and an operations list. Now that the marketplace can validate what it lists (claude-plugins#2), they can
land.

The plugin files were written on this branch before OpenSpec reached `main` with the bootstrap (claude-plugins#2). An
independent reviewer read them over seven passes, until a pass found nothing new. This change records them, the
decisions behind them and the requirements they meet, and adds the check that keeps the contract's event table well
formed.

## What Changes

- **`troupe-coordination`**, listed in `.claude-plugin/marketplace.json`: the `worker` and `orchestrator` skills,
  rewritten so neither names a tool. Every repository enables it for `worker`. The workspace folder an orchestrator
  runs in enables it through its own `.claude/settings.json`.
- **`troupe-decisions`**, listed in the manifest: the `discuss-decision` skill, unchanged apart from its description.
  troupe enables it.
- **The coordination contract**, `plugins/troupe-coordination/contract/`:
  - `events.json`, the one place the contract's messages are defined. It lists each event a worker or the tooling
    sends, with its meaning and default handling (`act`, `raise`, `hold`, `ignore`), and the messages the orchestrator
    sends back.
  - `README.md`, which covers:
    - the event line's format and parse rule;
    - what a handling changes;
    - local overrides, in a closed schema, with a bad file an error;
    - the eight operations a tooling plugin implements, how the orchestrator finds it, and the fallbacks without one;
    - the checks before a worktree is removed.
- **A check of the event table.** The catalogue validation checks `events.json` against its schema. It also checks
  that every event line the coordination skills and the contract show names a message the table defines.
- **Versions.** Each plugin starts at `0.1.0`, given in both its `plugin.json` and its marketplace entry, and the
  catalogue validation refuses a pair that disagree. Versioning and releasing them with release-please is
  troupe-run/infrastructure#521.
- **Docs.** README lists the plugins and how a repository enables one. Each plugin has a README.

Out of scope:

- The tool-specific tooling plugin, such as one for Orca. It's private, and enabled only in a person's own settings.
- Process rules (the full-check slot, sign-off, after-merge steps, merge order). They stay in each repository's
  `CLAUDE.md` and in troupe-run/infrastructure's `docs/development-workflow.md`.
- Rolling the plugins out to the repositories and retiring the personal skills: troupe-run/infrastructure#518.
- Docs that still use the old event names, or lack rules the skills state for now: troupe-run/troupe#688 and
  troupe-run/infrastructure#517.

## Capabilities

### New Capabilities

- `coordination-contract`: the messages between a worker, the orchestrator and the tooling, how each is handled and
  overridden, and the operations a tooling plugin implements, with their fallbacks.
- `plugin-catalogue`: which plugins the marketplace lists, which skills each holds, and how a repository enables them.

### Modified Capabilities

- `catalogue-validation`: adds the event table's validation, the check that the coordination docs' event lines name
  defined messages, and the check that a plugin's two versions agree.

## Impact

- New: `plugins/troupe-coordination/` and `plugins/troupe-decisions/`, with their manifests, READMEs, skills and the
  contract.
- Changed:
  - `.claude-plugin/marketplace.json`: two entries;
  - `README.md`;
  - `scripts/catalogue.py` and `scripts/tests/test_catalogue.py`: the event table's validation.
- No dependency changes. The marketplace's name, `troupe-run`, and its install names
  (`troupe-coordination@troupe-run`, `troupe-decisions@troupe-run`) are as the owner decided on
  troupe-run/infrastructure#494.
