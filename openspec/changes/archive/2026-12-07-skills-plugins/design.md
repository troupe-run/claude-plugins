# Design

## Context

See proposal.md for why. The plugin files are already on this branch. They were written before OpenSpec reached
`main` with the bootstrap (claude-plugins#2), so this design records the decisions they embody as well as the one piece
still to build: the event table's check. The skills they replace are in one person's own configuration and stay in use
until troupe-run/infrastructure#518 rolls the plugins out.

The owner's decision on troupe-run/infrastructure#489 (2026-12-05) fixes:
- the two plugins and their skills;
- that the tool-specific part is a separate private plugin;
- the event names, the four handlings and the precedence of overrides (built-in default, then local override);
- the eight operations, and the fallback to git worktrees and `SendMessage`;
- that process rules stay in the docs.

troupe-run/infrastructure#494 fixes the marketplace's name, `troupe-run`.

## Goals / Non-Goals

**Goals:**
- The coordination skills work with any tool, or none, through one written contract.
- Every message has one definition and one reading, so a typo or an old name is an error rather than a guess.
- The check catches a malformed event table, and a doc that shows a message the table doesn't define.

**Non-Goals:**
- Checking that the skills' prose follows the contract beyond event lines. A reviewer reads the prose.
- A machine-readable schema for the override file. The orchestrator, a model, reads it, and the contract states its
  closed schema.
- Validating a person's override file or tooling plugin. Neither is in this repository.

## Decisions

### D1. The contract lives in the troupe-coordination plugin

`plugins/troupe-coordination/contract/` holds `events.json` and `README.md`. Both skills reach them by a relative link
(`../../contract/`) from the skill's directory, which Claude Code gives as the skill's base directory. The rejected
alternative is a third plugin for the contract alone. Then a repository enabling `troupe-coordination` could still lack
the contract, and two plugins' versions would have to match.

### D2. `events.json` is the single source; the README explains it

The events, their meanings, their default handlings and the orchestrator's replies live only in `events.json`. The
README gives the rules on top of them: the parse rule, what a handling changes, overrides and operations. Two
alternatives were rejected:
- A Markdown table alone. The check couldn't validate it without parsing prose, and an override's event names need
  something exact to match against.
- Both a table and JSON. That's two definitions, which drift apart.

### D3. An event is read by the longest defined name

`slot: request` contains the separator colon, so splitting at the first `:` would read the event `slot`. Reading the
longest name in the table that the line starts with gives one reading for every name. Renaming the slot events (to
`slot-request`, say) was rejected: the owner named them, and troupe's docs already use them.

### D4. A handling changes how the owner hears, not the work

If `raise` replaced `act`, an override of `slot: request` to `raise` would stop the slot queue. The handling therefore
governs only the owner's view. What the event's meaning says the orchestrator does always happens. The one exception is
`remove`, which acts without asking only under `act`: a removal can't be undone, so any other handling asks first.

### D5. Overrides: one local file, a closed schema, never silent

The override file is `.claude/troupe-coordination.local.json` in the orchestrator's folder. It follows Claude Code's
`*.local.json` convention for uncommitted personal settings, and it's owned by this plugin rather than by the
workspace's own config, which this repository doesn't define.

Its schema is closed, and every way of breaking it is an error, never a partial or skipped read. This follows the
constraint that a malformed input is an error. The optional `notify_after_minutes` lives in the same file, so the
notification preference has one place, one format and the same error rules, and the public contract holds none. The
rejected alternative is a setting in the tooling plugin or the workspace: that is two places, with no precedence
between them.

### D6. Slots move only on `slot: done`

A slot `go` sent through a queued channel once arrived late and started a second full check alongside the holder's
(2026-12-06). With `#<n> slot: go` naming the issue, a slot moving only after `slot: done`, and `#<n> slot: withdrawn`
to take one back, a late `go` either finds no open request or runs while no one else holds the slot.

### D7. The tooling is found as a skill named `coordination-tooling`

Plugins are namespaced but skill names within a plugin are free, so a fixed skill name lets any private plugin provide
the operations. Its body declares the contract's version and maps every operation. Two such skills, an unknown version
or a missing operation are errors: the orchestrator doesn't pick one or fall back wholesale. A frontmatter field was
rejected, because the catalogue validation (and Claude Code) refuse unknown frontmatter keys.

### D8. `launch` adds the skill's name

`launch` takes the worker's arguments and starts `/troupe-coordination:worker <arguments>`. Earlier drafts put the
invocation in the prompt and wrapped it again in the fallback. The fallback single-quotes the arguments, so a prompt's
`"`, `$` or backtick isn't expanded by the shell.

### D9. The event table's check is part of the catalogue validation

`scripts/catalogue.py` gains:
- a check of any listed plugin's `contract/events.json`, against the schema in the catalogue-validation spec;
- a scan of that plugin's Markdown for event lines, matched against the table.

`inputs()` returns the event table and those Markdown files, so the check that no skipped path is read still covers
them. A separate gate in `check.py` was rejected: it would change the quality-check spec's fixed gate order for one
file the catalogue already reads around, and the catalogue is "what this marketplace publishes".

The event-line scan reads inline code spans, including those that wrap a line, that start with an issue and a space.
It skips fenced blocks (a fence closes only on a line with no info string), escaped backticks, and placeholders in
angle brackets (`#<n> <event>`). So prose, links (`[troupe#643](...)`) and templates don't trip it. It doesn't
recognise indented code blocks, or fences inside block quotes or deeply indented list items. Telling them apart from a
wrapped list item needs a full Markdown parser, and these plugins' docs use neither. An empty `events` is an error
rather than a reason to skip the scan, so a table that defines nothing can't let every event line through.

### D10. The skills point at process rules, with three stated until documented

The bypass-merge conditions, the flake-hunt limits and polling on an old guard aren't in the docs yet. The skills state
them until troupe-run/infrastructure#517 documents them. Dropping them would lose behaviour the live skills had.

### D11. A plugin's version is in plugin.json and its entry, checked to agree

Each plugin starts at `0.1.0`. troupe-run/infrastructure#521 will have release-please version and release them, and
asked for an explicit version in both `plugin.json` and the marketplace entry. Claude Code reads `plugin.json`'s
version when both are set, so an entry that drifted would mislead whoever reads the catalogue. Rather than keep one,
the catalogue validation refuses a pair that disagree. release-please then updates both files (as extra files) in one
commit, and the check catches any release that updates only one. Setting up release-please is #521's, not this
change's.

## Risks / Trade-offs

- [The event-line scan misreads prose in a code span] → It matches only spans that start with an issue and a space. A
  false positive names the file and line, and the fix is to rephrase the span.
- [The skills' prose drifts from the contract in ways the check can't see] → Each change to the coordination skills
  gets Claude's review. The contract is the reference the review reads against.
- [The live personal skills and the plugin's share names while both are installed] → The descriptions name only the
  namespaced form, and troupe-run/infrastructure#518 retires the personal skills.

## Migration Plan

None in this repository: the plugins are new. Rollout (enabling them in each repository and the workspace, and the
private tooling plugin) is troupe-run/infrastructure#518.
