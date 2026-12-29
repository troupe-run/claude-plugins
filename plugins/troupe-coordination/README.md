# troupe-coordination

Two skills for running several pieces of troupe-run work at once:

- **`worker`** works one issue, or a bundle, in its own worktree, and reaches the owner only through the orchestrator.
  Every repository enables this plugin for it.
- **`orchestrator`** is the one session the owner talks to. It launches workers, relays messages between the owner
  and the workers one topic at a time, hands out slots, and cleans up after merges. It runs in a workspace folder,
  which holds clones of the repositories and enables this plugin in its own `.claude/settings.json`. The workspace may
  itself be a repository, but it isn't one of those the orchestrator coordinates.

They're joined by [the coordination contract](contract/README.md):

- **An event table**, [contract/events.json](contract/events.json): each message a worker (or the tooling) sends,
  and its default handling: `act`, `raise`, `hold` or `ignore`.
- **Overrides**: a local `.claude/troupe-coordination.local.json` in the orchestrator's folder can change any event's
  handling. The built-in default comes first, then the local override, and the orchestrator says when an override
  applies.
- **An operations list**: `launch`, `list`, `read`, `send`, `remove`, `notify-owner`, `focus` and `watch`. A tooling
  plugin, enabled in a person's own settings, implements them for one tool. Without one, the skills fall back to git
  worktrees and `SendMessage`.

Process rules (the full-check slot's conditions, sign-off, after-merge steps, merge order) aren't repeated here. They
live in each repository's `CLAUDE.md` and in troupe-run/infrastructure's
[docs/development-workflow.md](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).

To install it for yourself rather than through a repository's settings:

```sh
claude plugin install troupe-coordination --marketplace troupe-run/claude-plugins
```
