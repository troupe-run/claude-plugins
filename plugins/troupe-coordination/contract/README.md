# The coordination contract

The `worker` and `orchestrator` skills don't name any tool. They talk to each other in the messages below, and they
reach worktrees and sessions through the operations below. A **tooling plugin** implements those operations for one
tool, such as a terminal or workspace manager. It isn't in this marketplace: a person enables it in their own
settings. With no tooling plugin, the skills fall back to git worktrees and `SendMessage`.

Process rules (the full-check slot's conditions, sign-off, after-merge steps, merge order) aren't part of the contract.
They're in each repository's `CLAUDE.md` and in troupe-run/infrastructure's
[docs/development-workflow.md](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).

## Messages from a worker

A worker sends one message per event. Its first line is the **event line**:

```text
#<n> <event>: <detail>
```

- `#<n>` is the worker's issue, as its `issue=` argument gave it. When the issue is in a different repository from the
  worker's worktree, write `<repo>#<n>`, for example `infrastructure#489`. A worker that owns several issues uses the
  first.
- `<event>` is one of the events in [events.json](events.json), spelled exactly as there.
- Later lines may carry what the event needs, such as the exact command and a link for `blocked`. Long material
  (findings, measurements) goes in a file or an issue comment, and the message gives the path or link.

An event line the orchestrator can't read (no `#<n>`, or an event that isn't in the table) is an error, not a
message to guess at. The orchestrator replies to the worker naming what's wrong and the valid events, and holds the
message's text for the owner.

## The events and their handling

[events.json](events.json) is the one place the events and their default handling are defined. Each event has one
handling:

| Handling | What the orchestrator does |
| --- | --- |
| `act` | Deals with it itself, and involves the owner only if that work turns up something the owner must decide or do. |
| `raise` | Tells the owner now, even mid-topic: one line saying what it is, and asking whether to switch to it. |
| `hold` | Notes it with the time and a one-line gist, and brings it to the owner when the current topic is done. |
| `ignore` | Reads it and does nothing with it. |

Workers send `ack`, `status`, `slot: request`, `slot: done`, `question`, `blocked`, `ready to queue`, `finding` and
`ready to remove`. The tooling sends `needs attention` and `pr changed`, through `watch`.

## Messages from the orchestrator

- A message that starts `Owner decision (YYYY-MM-DD):` is the owner's decision, quoted. The worker acts on it as if
  the owner had said it in the worker's own session. The orchestrator never sends one for something the owner didn't
  say.
- `go`, in reply to `slot: request`, gives the worker the slot.
- Anything else is information and coordination: merge order, another session's findings, the orchestrator's new
  name. The worker weighs it, and asks through the orchestrator if it conflicts with its task.

## Overrides

A person can change any event's handling for their own orchestrator, in a local file in the folder the orchestrator
runs in:

```text
.claude/troupe-coordination.local.json
```

```json
{
  "version": 1,
  "events": {
    "status": "ignore",
    "ready to remove": "hold"
  }
}
```

- **Precedence:** the built-in default in [events.json](events.json), then the local override. An event the file
  doesn't name keeps its default. The file is the person's own: like other `*.local.json` files under `.claude/`, it
  isn't committed.
- **Never silent:** when the orchestrator starts, it lists the overrides in force. Each time it handles an event by an
  overridden handling, it says so, for example "(`status`: `ignore`, by local override)".
- **A bad file is an error.** A file that isn't JSON, has a `version` other than `1`, or names an event or handling
  that isn't in [events.json](events.json) isn't used in part, or skipped as if it were absent. The orchestrator tells
  the owner what's wrong (the entry, its value, what's valid, and how to fix it), and handles no worker message until
  the file is fixed or the owner says to run on the defaults for this session.

## Operations

A tooling plugin implements these eight operations. The orchestrator uses them; a worker uses none of them.

| Operation | Takes | Does |
| --- | --- | --- |
| `launch` | a repository, a worktree name, a branch, the issue(s), the prompt | Makes a worktree on a new branch from the repository's base branch, and starts a session in it that runs the `worker` skill with the prompt. Returns the worker's id and the worktree's path. |
| `list` | nothing | Lists the workers: id, name, worktree path, branch, and state (`working`, `idle`, `waiting`, `blocked` or `ended`). `waiting` and `blocked` mean a person is needed in that session. |
| `read` | a worker, how many turns | Returns the worker's latest turns. |
| `send` | a worker, a message | Delivers a message to the worker, and says whether it was delivered now or queued. |
| `remove` | a worker | Ends the worker's session if it's still open, removes its worktree and deletes its branch. The orchestrator checks the preconditions first (below). |
| `notify-owner` | a message | Alerts the owner away from this conversation, for example on their phone. Only the orchestrator calls it. |
| `focus` | a worker | Brings the worker's session in front of the owner, so they can answer a prompt there. |
| `watch` | workers and pull requests | Sends the orchestrator `needs attention` when a worker's state becomes `waiting` or `blocked`, and `pr changed` when a watched pull request changes state. |

### How the orchestrator finds the tooling

A tooling plugin provides a skill named `coordination-tooling`. Its `SKILL.md` says, near the top:

```text
Implements: troupe-coordination operations, version 1
```

and then lists each of the eight operations, with the command or tool call that does it, or `not provided`.

- No `coordination-tooling` skill: every operation uses its fallback (below).
- An operation marked `not provided` uses its fallback. The orchestrator tells the owner once, at start, which
  operations fall back.
- More than one `coordination-tooling` skill, a version other than 1, or an operation missing from the list: an
  error. The orchestrator tells the owner what it found and doesn't launch or remove workers until it's fixed. It
  doesn't choose one, or fall back for the whole set.

### Fallbacks with no tooling plugin

| Operation | Fallback |
| --- | --- |
| `launch` | `git -C <clone> fetch origin`, then `git -C <clone> worktree add -b <branch> <path> origin/<base>`. The orchestrator then gives the owner the command to start the worker, to run in a new terminal: `cd <path> && claude "/troupe-coordination:worker orchestrator=<name> issue=<ref> <prompt>"`. |
| `list` | `ListAgents` for sessions, and `git -C <clone> worktree list` for worktrees. |
| `read` | None. The orchestrator asks the worker with `send`. |
| `send` | `SendMessage` to the worker's name from `ListAgents`. |
| `remove` | Once the owner has closed the worker's session: `git -C <clone> worktree remove <path>` (never `--force`), then `git -C <clone> branch -D <branch>`. `-D`, because a rebase merge leaves the branch's own commits unmerged in git's eyes: the check that its tip is the merged pull request's head (below) stands in for `-d`'s. |
| `notify-owner` | None. The orchestrator's own conversation is the only channel. |
| `focus` | The orchestrator tells the owner which session to switch to, and what's waiting there. |
| `watch` | For pull requests, `gh event listen --resource <pull request URL> --event <type>`. For `needs attention`, none: each time it's active, the orchestrator checks `ListAgents` for a worker that's waiting. |

### Before `remove`

Whatever implements it, the orchestrator removes a worker's worktree only when all of these hold, checked and read
before the removal, never in the same command:

- the worker sent `ready to remove`;
- nothing else is using the worktree (`lsof +D <path>` shows no shell or process but that worker's own session);
- the worktree has no uncommitted changes;
- its branch is merged: its tip is the merged pull request's head.

A worker never removes its own worktree or branch.
