# Tasks

## 1. The hooks file is validated

- [x] 1.1 From Claude Code's hooks reference, record the hook event names, the handler `type`s, and the keys a hooks
  file, a group and a command handler take in `scripts/plugin_hooks.py`, each with its source, as `scripts/catalogue.py`
  records its key sets.
  Verify by comparing each set against the reference page, and note the date checked in the docstring
- [x] 1.2 Validate a listed plugin's `hooks/hooks.json` (spec: catalogue-validation, "A listed plugin's hooks file is
  well formed"), with tests for a misspelt event, a repeated key, an unknown top-level key, a group with no `hooks`,
  a non-string `matcher`, a command handler with no `command`, and a plugin with no hooks file. Verify that
  `uv run scripts/check.py` passes and each new test fails when its check is removed
- [x] 1.3 Refuse a `SessionStart` handler that isn't `command` (spec: "A session-start hook the check can't measure is
  refused"), with tests using a `prompt` handler, an `mcp_tool` handler and a PowerShell command. Verify the tests pass
  and fail with the refusal removed

## 2. The budget is checked

- [x] 2.1 Run each listed plugin's `SessionStart` command hooks with `sh -c`, `CLAUDE_PLUGIN_ROOT` set to the plugin's
  absolute directory, from the repository root, with a timeout. Fail on a non-zero exit, a timeout or more than
  9,000 characters, and print each hook's size and what's left (design D3). Tests with fixture plugins: 9,000
  characters passes, 9,001 fails naming the plugin, hook, size and budget, a hook exiting 3 fails naming the code.
  Verify with `uv run scripts/check.py`
- [x] 2.2 README, "Development": say the check validates hooks files and measures session-start hook output against
  the 9,000-character budget, and why the budget is under 10,000. Verify by reading it against the spec

## 3. The troupe-rules plugin

- [x] 3.1 Add `plugins/troupe-rules/.claude-plugin/plugin.json` at `0.1.0`, its marketplace entry, and its package in
  `release-please-config.json` and `.release-please-manifest.json`, mirroring the other two plugins. Verify that
  `uv run scripts/check.py` passes
- [x] 3.2 Add the four rules to `plugins/troupe-rules/rules/`, from the current text the owner supplies, under the
  same file names, changing only the worktree rule's local-path example and the board rule's link to the other rule's
  title (spec: session-rules, "The rules hold nothing personal and stand alone"). Verify with `diff` against each
  supplied file that those are the only differences, and show the owner the two changed sentences (not the paths)
  before committing
- [x] 3.3 Add `plugins/troupe-rules/hooks/hooks.json` with one `SessionStart` group, no matcher, running the loop in
  design D1. Tests against the real plugin: one `SessionStart` group with no matcher; the hook's output is exactly
  the rule files in name order, each followed by a blank line; the rule files hold no `.md` link and no
  home-directory path. Verify with `uv run scripts/check.py`, which also prints the hook's size and headroom
- [x] 3.4 Add `plugins/troupe-rules/README.md` saying what the plugin does, listing the four rules, and saying the hook
  runs at every session start, including after `/clear` and compaction. Add it to the README's plugin table, with
  "every troupe-run repository" under "Enabled in". Verify by reading both against the plugin-catalogue spec

- [x] 3.5 Test that the hook changes no files (spec: session-rules, "The hook only reads its own plugin"; design D7):
  run it against a copy of the plugin in a temporary directory, with `HOME` set to another empty temporary
  directory, and compare both trees before and after. Verify the test passes, and fails when the hook is changed to
  `touch` a file

## 4. The rules in a live session

- [x] 4.1 In a scratch folder outside the repository, start `claude --plugin-dir <repo>/plugins/troupe-rules`. Ask for
  the first line of each rule at startup, after `/clear` and after `/compact`, and note whether the rules appear
  twice after compacting. Verify by recording each answer in the pull request description

## 5. Records and follow-ups

- [x] 5.1 Comment on troupe-run/infrastructure#489 that `troupe-rules` is a new plugin holding the org-wide working
  rules (owner, 2026-12-28, troupe-run/claude-plugins#26). Verify the comment is posted with `gh issue view 489 -R
  troupe-run/infrastructure --comments`
- [x] 5.2 File the follow-up issue in troupe-run/infrastructure to enable `troupe-rules@troupe-run` in the delivered
  `.claude/settings.json` of troupe, infrastructure, website and claude-plugins, citing this change, with
  `--project "troupe roadmap"`. Verify with `gh issue view <n> -R troupe-run/infrastructure --json projectItems`, and
  link it from the pull request

## Workflow follow-up

- Open a draft pull request that refers to #26 (`Refs #26`), act on Claude's review of the last push, then mark it
  ready. #26 doesn't close with it: troupe-run/infrastructure#684 is its sub-issue, and #26 closes when #684 does
  (owner, 2026-12-28).
- Archive the change on the branch before merging; merging is the owner's.
- After the merge, comment on #26 with the pull request and the archived change, and check it's still open and In
  Progress until #684 closes.
