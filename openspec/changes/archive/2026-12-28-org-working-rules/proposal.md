# Proposal

## Why

troupe-run has four org-wide working rules that every session must follow: add new issues to the roadmap board, keep
issues and the board in step with the work, don't remove the worktree you're in, and take a route the guard didn't
refuse only if it's documented. Until 2026-12-27 they were kept outside the repositories, in one person's own Claude
Code settings, and they no longer load in troupe-run sessions. Rules kept there never reached a fresh checkout or
another machine anyway (troupe-run/claude-plugins#26). This change makes the plugin their only copy.

The plugins ship skills only, and skills load on demand. A plugin's `CLAUDE.md` is never loaded, and plugins have no
rules directory. The one documented way for a plugin to supply always-on instructions is a `SessionStart` hook whose
output Claude Code adds to context. That output is capped at 10,000 characters, and the hook fires again on `startup`,
`resume`, `clear`, `compact` and `fork`.

## What Changes

- A new plugin, `troupe-rules`, listed in the marketplace at `0.1.0` and released as its own component like the
  others (owner, 2026-12-28: its own plugin, not part of `troupe-coordination`).
- The plugin holds the four rules as Markdown files, the only copy of their text. The wording is carried over as it
  stands, except for two changes this public repository needs: the worktree rule's example of where the orchestrating
  session runs, a local path, becomes "the orchestrating session, launched in the folder that holds the repositories
  rather than in a worktree", and the board rule's link to a sibling file becomes the other rule's title.
- A `SessionStart` hook in `plugins/troupe-rules/hooks/hooks.json`, with no matcher, prints the rules so they're in
  context at startup, on resume, after `/clear`, after compaction and on fork.
- `uv run scripts/check.py` validates every listed plugin's `hooks/hooks.json` and runs each `SessionStart` hook's
  command. It fails when a hook's output is over 9,000 characters, a margin below Claude Code's 10,000 (owner,
  2026-12-28), and reports how many characters are left.
- README lists `troupe-rules` and says where it's enabled.
- Not in this change: enabling `troupe-rules@troupe-run` in troupe, infrastructure, website and claude-plugins.
  `.claude/settings.json` is delivered from troupe-run/infrastructure (`.github/guard-delivery.json`), so that's one
  follow-up issue in troupe-run/infrastructure, on the troupe roadmap board. Until it lands, the rules load only
  where someone enables the plugin by hand.

## Capabilities

### New Capabilities
- `session-rules`: the org-wide working rules a troupe-run session always has in context: where their text lives,
  how a plugin hook puts them in context at every session start (including after `/clear` and compaction), and the
  size budget that keeps them inside Claude Code's cap.

### Modified Capabilities
- `plugin-catalogue`: the marketplace lists three plugins, adding `troupe-rules`, and README lists it with where it's
  enabled.
- `catalogue-validation`: a listed plugin's `hooks/hooks.json` must be well formed, and every `SessionStart` hook's
  output must be at most 9,000 characters.

## Impact

- New: `plugins/troupe-rules/` (`.claude-plugin/plugin.json`, `README.md`, `hooks/hooks.json`, `rules/*.md`),
  `scripts/plugin_hooks.py` (hooks validation and the output budget) and `scripts/tests/test_plugin_hooks.py`.
- Changed: `.claude-plugin/marketplace.json`, `release-please-config.json`, `.release-please-manifest.json`,
  `scripts/catalogue.py` (calls the hooks validation for each listed plugin), `scripts/tests/test_catalogue.py` and
  `scripts/tests/test_release.py`, `README.md`.
- Every session in a repository that enables the plugin gets about 7,700 more characters of context per session
  start.
- The hook runs `cat` in the user's shell, so it needs nothing that troupe-run sessions don't already have.
- The new plugin is recorded with a comment on troupe-run/infrastructure#489, where the decisions about which plugins
  exist live.
- Follow-up, filed on the board: enabling the plugin in the delivered `.claude/settings.json`
  (troupe-run/infrastructure).
- The plugin creates, changes and deletes no files on the machines that enable it (design D7). Retiring any copy of
  the rules kept outside the repositories is up to whoever keeps it, and isn't part of this change.
