# Design

## Context

See proposal.md, "Why". The facts this design rests on come from Claude Code's docs, checked 2026-12-28 and recorded
on troupe-run/claude-plugins#26:

- A plugin registers hooks in `hooks/hooks.json` at its root, and a hook's command can use `${CLAUDE_PLUGIN_ROOT}`.
- A `SessionStart` hook's stdout (or JSON `hookSpecificOutput.additionalContext`) is added to Claude's context. Over
  10,000 characters, it's saved to a file and replaced by a 2,000-character preview that Claude isn't asked to read.
- `SessionStart` matchers are `startup`, `resume`, `clear`, `compact` and `fork`. A group with no matcher runs for
  all of them. The docs don't say whether context added before compaction survives it.
- A plugin's `CLAUDE.md` isn't loaded, plugins have no rules directory, and skills load on demand.

Today, `scripts/catalogue.py` validates the manifest, each listed plugin's `plugin.json`, the release files, event
tables and skill frontmatter, and knows `hooks` only as a `plugin.json` key. Nothing reads `hooks/hooks.json`.

## Goals / Non-Goals

**Goals:**

- The four rules reach context on every session source, from a single copy in this repository.
- A rule change that would push the output past Claude Code's cap can't merge.

**Non-Goals:**

- Enabling the plugin in any repository. `.claude/settings.json` is delivered from troupe-run/infrastructure; that's
  a follow-up issue there.
- Rewording the rules beyond the two changes the public repository needs (proposal, "What Changes").
- Validating hooks of every event in depth. The check reads every event's structure, but runs and measures only
  `SessionStart` hooks, the ones whose output becomes context at every start.

## Decisions

### D1. One Markdown file per rule, printed by `cat` in a loop

`plugins/troupe-rules/rules/<rule>.md` holds each rule, under the file name it has today. The hook is:

```sh
for f in "${CLAUDE_PLUGIN_ROOT}"/rules/*.md; do cat "$f"; echo; done
```

It prints each file followed by a blank line, so one rule's last line and the next rule's heading don't run together.
The shell's glob sorts by name, so the order is fixed.

Alternatives: one combined `RULES.md` is simpler to print, but a rule's history and diffs are clearer one file each,
and it's how the rules are kept today. A Python script would need `uv` and a pinned Python on every machine that
enables the plugin, for a job that `cat` does. JSON `additionalContext` would mean escaping the Markdown. Plain stdout
is documented as context for `SessionStart`.

No preamble is printed. Each rule starts with an H1 saying what it is, and an intro would only spend budget.

### D2. No matcher

The hook's group has no `matcher`, so it runs on every source. The docs don't say whether context added at startup
survives compaction, and `clear` starts an empty context. Running on all five costs one `cat` each time. If context
added before compaction is kept, the rules appear twice after compacting, which costs characters but changes no
behaviour.

### D3. The budget is checked by running the hook

The check runs each listed plugin's `SessionStart` command hooks with `sh -c`, `CLAUDE_PLUGIN_ROOT` set to the
plugin's absolute directory, from the repository root and with a timeout. It counts the characters of the decoded
UTF-8 stdout. The limit is 9,000 (owner, 2026-12-28), a margin under the documented 10,000 in case Claude Code counts
differently or lowers the cap. It prints each hook's size and what's left, so growing headroom is visible before it
fails.

Measuring what the hook actually prints, rather than adding up the rule files, means the count includes the blank
lines D1 adds and anything a later hook prints. It also catches a hook that fails.

The check runs this as part of the catalogue validation, since it's a property of a listed plugin, and its failure
lines follow the catalogue's form: file, key, what to do.

### D4. `hooks/hooks.json` gets the same strictness as `plugin.json`

`scripts/catalogue.py` holds the hook event names and handler types from the hooks reference, as it holds every other
documented key, and the hooks file's keys are checked like the manifest's: unknown keys and repeated keys are errors
(spec: catalogue-validation). A `SessionStart` handler that isn't `command` is refused, because the check can't
measure it.

Alternative: only look for `SessionStart` and skip the rest. That would let a misspelt event, such as
`SessionStarts`, sit silently unregistered: the failure this check exists to catch.

### D5. A new plugin, released at 0.1.0

`troupe-rules` is its own plugin (owner, 2026-12-28), so the rules aren't tied to the coordination skills, and a
repository could enable one without the other. It's added to `release-please-config.json` and
`.release-please-manifest.json` at `0.1.0`, as the catalogue validation already requires for every listed plugin. Its
commits are `feat(troupe-rules): ...`, so its first release goes out once this merges.

### D6. Testing

Unit tests in `scripts/tests/` cover the specs' scenarios against fixture plugins in temporary directories: hooks-file
structure, a hook over the budget, a failing hook, a non-command `SessionStart` handler. Against the real plugin they
check that `hooks.json` has one `SessionStart` group with no matcher, that the hook's output is exactly the rule files
in name order, each followed by a blank line, and that the rule files hold no `.md` link and no home-directory path.

Whether the rules are in context after `/clear` and compaction can't be tested without a live session. That's a task:
start `claude --plugin-dir plugins/troupe-rules` in a scratch folder, ask for a phrase from each rule at startup,
after `/clear` and after `/compact`, and record the results in the pull request.

## Risks / Trade-offs

- [The rules load nowhere until troupe-run/infrastructure's delivered settings enable the plugin] → File that issue on
  the board as part of this change, and leave `~/.claude-troupe/rules/` for the owner to delete once it lands.
- [Claude Code changes the cap or how it counts] → The 1,000-character margin, and the check prints the headroom.
- [Duplicate rules after compaction, if the startup context survives it] → Harmless. The live check in D6 records
  what happens, so it can be revisited.
- [The hook needs a POSIX shell] → Claude Code runs command hooks through a shell on every platform it supports, and
  `for`, `cat` and `echo` are in every one of them.
- [Running hook commands in CI] → They're this repository's own files, reviewed like the rest of a pull request.
  The check runs them with a timeout.

## Migration Plan

1. Merge this change. release-please opens a release pull request that takes `troupe-rules` to its first release.
2. Follow-up issue in troupe-run/infrastructure: add `"troupe-rules@troupe-run": true` to the delivered
   `.claude/settings.json` in troupe, infrastructure, website and claude-plugins.
3. Once the plugin loads, the owner deletes `~/.claude-troupe/rules/`.

Rollback: disable the plugin in the delivered settings, or revert this change. No other repository holds anything
that depends on it.
