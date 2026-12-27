# troupe-rules

troupe-run's org-wide working rules, which every session follows in every troupe-run repository:

- **Add every new troupe-run issue to the roadmap board** ([rule](rules/add-issues-to-the-roadmap.md))
- **Keep issues and the roadmap board in step with the work** ([rule](rules/keep-issues-and-the-board-in-sync.md))
- **Don't remove the worktree a session is running in** ([rule](rules/dont-remove-the-worktree-youre-in.md))
- **When the guard refuses one route, take another only if it's documented**
  ([rule](rules/guard-refusal-other-routes.md))

The plugin has no skills. Its `SessionStart` hook ([`hooks/hooks.json`](hooks/hooks.json)) prints the files in
[`rules/`](rules), in name order, and Claude Code adds what it prints to the session's context. The hook has no
matcher, so it runs at every session start: a new session, a resumed one, after `/clear`, after compaction and on a
fork. The rules are in context throughout, not only at startup.

The files in `rules/` are the only copy of the rules. To change one, change its file here: sessions get the new text
once the plugin's next release is installed. The hook only reads those files. It writes, changes and deletes nothing,
so a rule removed here simply stops being printed.

The repository's check keeps what the hook prints under 9,000 characters, a margin below the 10,000 that Claude Code
adds to context, and prints how much is left. Keep a new rule short enough to fit.

Every troupe-run repository is meant to enable this plugin, through the `.claude/settings.json` that
troupe-run/infrastructure delivers to it.

To install it for yourself rather than through a repository's settings:

```sh
claude plugin install troupe-rules --marketplace troupe-run/claude-plugins
```
