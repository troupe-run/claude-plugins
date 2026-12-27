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
- Finding, migrating or deleting any copy of the rules outside this repository (D7).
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
behaviour. The live check (task 4.1, 2026-12-28, Claude Code 2.1.352) found it isn't kept: after `/compact` the
session held one full copy, from the hook's `compact` run, and the summary held only the four headings. Without the
`compact` run, a compacted session would have lost the rules.

### D3. The budget is checked by running the hook

The check runs each listed plugin's `SessionStart` command hooks with `sh -c`, `CLAUDE_PLUGIN_ROOT` set to the
plugin's absolute directory, from the repository root and with a timeout. It counts the characters of the decoded
UTF-8 stdout. The limit is 9,000 (owner, 2026-12-28), a margin under the documented 10,000 in case Claude Code counts
differently or lowers the cap. It prints each hook's size and what's left, so growing headroom is visible before it
fails.

Measuring what the hook actually prints, rather than adding up the rule files, means the count includes the blank
lines D1 adds and anything a later hook prints. It also catches a hook that fails.

A handler with `args` is run the way Claude Code runs it: `command` as an executable with those arguments, no shell,
and `${CLAUDE_PLUGIN_ROOT}` replaced in both. Without `args`, it's `sh -c <command>`, as Claude Code does on macOS
and Linux. A handler that sets `"shell": "powershell"` can't be run on CI's Linux runner, so it's refused rather
than skipped.

The check runs this as part of the catalogue validation, since it's a property of a listed plugin, and its failure
lines follow the catalogue's form: file, key, what to do. The code lives in its own module,
`scripts/plugin_hooks.py`, which `scripts/catalogue.py` calls for each listed plugin: `catalogue.py` is within
1,200 bytes of the size gate's 49,152, so it can't take the hooks code itself.

### D4. `hooks/hooks.json` gets the same strictness as `plugin.json`

`scripts/plugin_hooks.py` holds the hook event names and handler types from the hooks reference, as
`scripts/catalogue.py` holds every other documented key, and the hooks file's keys are checked like the manifest's:
unknown keys and repeated keys are errors (spec: catalogue-validation). The sets come from the hooks reference, checked
2026-12-28: 35 events, five handler types (`command`, `http`, `mcp_tool`, `prompt`, `agent`), each type's fields plus
the common ones (`type`, `if`, `timeout`, `statusMessage`, `once`), and a group's `matcher` and `hooks`, the only group
fields the docs show. `SessionStart` takes `command` and `mcp_tool` handlers. An `mcp_tool` one is refused here, like
any handler the check can't run, because the check can't measure what it adds to context.

Alternative: only look for `SessionStart` and skip the rest. That would let a misspelt event, such as
`SessionStarts`, sit silently unregistered: the failure this check exists to catch.

### D5. A new plugin, released at 0.1.0

`troupe-rules` is its own plugin (owner, 2026-12-28), so the rules aren't tied to the coordination skills, and a
repository could enable one without the other. It's added to `release-please-config.json` and
`.release-please-manifest.json` at `0.1.0`, as the catalogue validation already requires for every listed plugin. Its
commits are `feat(troupe-rules): ...`, so its first release goes out once this merges. release-please reads the
manifest's `0.1.0` as the last release, so that first release is `0.2.0`, as it was for the other two plugins.

### D6. Testing

Unit tests in `scripts/tests/` cover the specs' scenarios against fixture plugins in temporary directories: hooks-file
structure, a hook over the budget, a failing hook, a non-command `SessionStart` handler. Against the real plugin they
check that `hooks.json` has one `SessionStart` group with no matcher, that the hook's output is exactly the rule files
in name order, each followed by a blank line, and that the rule files hold no `.md` link and no home-directory path.

Whether the rules are in context after `/clear` and compaction can't be tested without a live session. That's a task:
start `claude --plugin-dir plugins/troupe-rules` in a scratch folder, ask for a phrase from each rule at startup,
after `/clear` and after `/compact`, and record the results in the pull request.

### D7. The plugin deletes nothing, and leaves nothing to delete

The hook only reads files inside its own plugin directory and prints them. It creates, changes and deletes no files,
writes no state and keeps no record of what it has printed. So the plugin puts nothing on a user's machine outside the
copy Claude Code installs, and there's nothing of its own for it to track or clean up:

- **Installing, updating and removing the plugin** is Claude Code's job: it fetches the marketplace, keeps the
  installed copy in its own plugin directory and replaces it on each release. This repository never writes there.
- **Removing a rule** is deleting its file under `rules/`. Once the release is installed, the hook stops printing it.
  Nothing on a user's machine holds the old rule, so nothing needs removing there.
- **Copies of the rules kept outside the repositories** (in someone's own settings, or an old rules folder) aren't
  the plugin's. It doesn't look for them, compare against them or delete them. Telling a user's file from a copy of a
  rule would mean guessing from a path or contents, and a wrong guess deletes the user's own work. Whoever keeps
  such a copy retires it by hand, once the plugin loads for them. Until then the rules load twice, which is harmless.

A test runs the hook against a copy of the plugin in a temporary directory, with `HOME` pointing at another empty
temporary directory, and checks that neither has a file created, changed or removed (spec: session-rules).

Alternative: install the rules as files, for example by copying them into the user's `~/.claude/rules/`, so Claude
Code loads them as ordinary rules, with no 10,000-character cap. Rejected for now: it writes into the user's own
settings on every session start, and a release that drops or renames a rule would leave the old file behind unless the
hook kept a list of what it wrote. If a later change does install files (say the rules outgrow the cap), it needs that
list: each file's path and the hash of the content it wrote, recorded per release. The hook removes a file only when
it's on that list and its hash still matches, so a file the user wrote or edited is never touched.

Alternative: a migration step in the hook that removes an old rules folder once the plugin loads. Rejected. It would
need to know where someone kept their own settings, which this public repository mustn't, and a hook that deletes
files on every session start is a risk out of all proportion to a one-off manual step.

## Risks / Trade-offs

- [The rules load nowhere until troupe-run/infrastructure's delivered settings enable the plugin] → File that issue on
  the board as part of this change. Any copy of the rules kept outside the repositories stays where it is until then
  (D7).
- [Claude Code changes the cap or how it counts] → The 1,000-character margin, and the check prints the headroom.
- [Duplicate rules after compaction, if the startup context survives it] → The live check found it doesn't (D2).
  If a later Claude Code keeps it, the copies are harmless: Claude Code measures each
  hook run's output on its own, so a second copy doesn't count against the cap.
- [The hook needs a POSIX shell] → Claude Code runs command hooks through a shell on every platform it supports, and
  `for`, `cat` and `echo` are in every one of them.
- [Running hook commands in CI] → They're this repository's own files, reviewed like the rest of a pull request.
  The check runs them with a timeout.

## Migration Plan

1. Merge this change. release-please opens a release pull request that takes `troupe-rules` to its first release.
2. Follow-up issue in troupe-run/infrastructure: add `"troupe-rules@troupe-run": true` to the delivered
   `.claude/settings.json` in troupe, infrastructure, website and claude-plugins.
3. Once the plugin loads, anyone who kept a copy of the rules in their own settings retires it by hand (D7).

Rollback: disable the plugin in the delivered settings, or revert this change. No other repository holds anything
that depends on it.
