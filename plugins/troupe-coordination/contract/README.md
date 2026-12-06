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
#<n> <event>
```

- `#<n>` is the worker's issue. A worker's `issue=` argument names it as `#<n>`, `<repo>#<n>` or
  `troupe-run/<repo>#<n>`; a bundle separates them with commas. In the event line, write `#<n>` when the issue is in
  the worker's own repository and `<repo>#<n>` when it isn't, for example `infrastructure#489`. A worker that owns
  several issues uses the first.
- `<event>` is one of the events in [events.json](events.json), spelled exactly as there. Some names contain a colon
  (`slot: request`, `slot: done`), so the event is read as **the longest name in the table that the text after
  `#<n> ` starts with**. It's followed either by the end of the line or by `: ` and the detail:
  `#12 slot: request` and `#12 question: which default?` are both well formed.
- Later lines may carry what the event needs, such as the exact command and a link for `blocked`. Long material
  (findings, measurements) goes in a file or an issue comment, and the message gives the path or link.

An event line the orchestrator can't read (no `#<n>`, no event from the table, or something other than the end of
the line or `: ` after the event) is an error, not a
message to guess at. The orchestrator replies to the worker naming what's wrong and the valid events, and holds the
message's text for the owner.

## The events and their handling

[events.json](events.json) is the one place the events, what each means, their default handling, and the
orchestrator's replies are defined.
This section adds the rules every handling follows. Each event has one handling, which decides **how the owner hears
of it**:

| Handling | What the orchestrator does |
| --- | --- |
| `act` | Deals with it itself, and involves the owner only if that work turns up something the owner must decide or do. |
| `raise` | Tells the owner now, even mid-topic: one line saying what it is, and asking whether to switch to it. |
| `hold` | Notes it with the time and a one-line gist, and brings it to the owner when the current topic is done. |
| `ignore` | Reads it and tells the owner nothing. |

- **The routine work always happens.** What an event's meaning in [events.json](events.json) says the orchestrator
  does (record a worker as started, queue a slot request and reply `#<n> slot: go`, check whether auto-merge took a pull request,
  read a pull request's new state) is done whatever the handling. The handling changes only whether, when and how the
  owner hears of it. The one exception is `remove`: the orchestrator removes a worktree on its own only when
  `ready to remove` is handled `act`; under any other handling it asks the owner first, or (under `ignore`) leaves it.
- **Costly things are raised now.** Whatever the handling, something that will cost the owner if it waits (a pull
  request dropped from the queue, a destructive surprise) is raised now, and the orchestrator says it went past the
  event's handling, and why.
- **`raise` and `notify-owner`.** Under `raise`, the orchestrator also calls `notify-owner` when the owner hasn't
  written in the conversation for `notify_after_minutes`, a person's own setting in the local override file (below).
  The public contract holds no notification preference: with no setting, it never notifies.

Workers send `ack`, `status`, `slot: request`, `slot: done`, `question`, `blocked`, `ready to queue`, `finding` and
`ready to remove`. The tooling sends `needs attention` and `pr changed`, through `watch`.

## Messages from the orchestrator

The orchestrator's replies to a worker, `slot: go` and `slot: withdrawn`, are named in [events.json](events.json)
under `replies`. A worker treats the orchestrator's messages like this:

- A message that starts `Owner decision (YYYY-MM-DD):` is the owner's decision, quoted. The worker acts on it as if
  the owner had said it in the worker's own session. The orchestrator never sends one for something the owner didn't
  say.
- `#<n> slot: go`, in reply to that worker's `slot: request`, gives it the slot. `#<n>` is written as in the
  worker's event line (`<repo>#<n>` across repositories), so a misdirected one can be told apart: a worker acts on a
  `slot: go` only for its own issue and only while its request is open (sent, and no `slot: done` since). Any other
  it reports with `#<n> finding: unexpected slot: go`, quoting the message, and doesn't start.
- `#<n> slot: withdrawn` takes the slot back, from a holder or from a worker whose `go` may not have arrived. The
  worker stops or doesn't start the work the slot covers, and replies `slot: done`. If it still needs the slot, it
  sends a new `slot: request` and waits for a new `go`; the orchestrator doesn't offer it again unasked.
- **The slot moves on only after `slot: done`.** The orchestrator gives a slot to the next worker only once the
  current one has sent `slot: done`, whether after finishing or after `slot: withdrawn`. A `go` that arrives late can
  then never overlap another holder's run.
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
  },
  "notify_after_minutes": 30
}
```

- **Precedence:** the built-in default in [events.json](events.json), then the local override. An event the file
  doesn't name keeps its default. The file is the person's own: like other `*.local.json` files under `.claude/`, it
  isn't committed.
- **Never silent:** when the orchestrator starts, it lists the overrides in force, and says whether notification is
  on (`notify_after_minutes` is set and `notify-owner` doesn't fall back) or off. Each time it handles an event by an
  overridden handling, it says so, for example "(`status`: `ignore`, by local override)".
- **The schema is closed.** The file is a JSON object with two required keys and one optional key: `version`, the
  number `1`; `events`, an object whose every key is an event in [events.json](events.json) and whose every value is
  one of the four handlings, as a string; and, optionally, `notify_after_minutes`, a positive whole number.
- **A bad file is an error.** A file that isn't JSON, is missing `version` or `events`, has any other key, has a
  `notify_after_minutes` that isn't a positive whole number, has a
  `version` other than `1`, has an `events` that isn't an object, or names an event or handling that isn't in
  [events.json](events.json) (or gives a handling that isn't a string) isn't used in part, or skipped as if it were
  absent. The orchestrator tells
  the owner what's wrong (the entry, its value, what's valid, and how to fix it), and handles no worker message until
  the file is fixed or the owner says to run on the defaults for this session.
- **An override can hide what the owner must answer.** Setting `question`, `blocked`, `ready to queue` or
  `needs attention` to `ignore` means the owner never hears of something only they can settle, and the worker waits
  for ever. It's allowed, but when the orchestrator starts it warns the owner about each such override.

## Operations

A tooling plugin implements these eight operations. The orchestrator uses them; a worker uses none of them.

| Operation | Takes | Does |
| --- | --- | --- |
| `launch` | a repository, a worktree name, a branch, the issue(s), the worker's arguments | Makes a worktree on a new branch from the repository's base branch, and starts a session in it whose first prompt is `/troupe-coordination:worker <arguments>`. The arguments are `orchestrator=<name> issue=<ref> <task>`: `launch` adds the skill's name, so the orchestrator never puts it in the arguments. Returns the worker's id and the worktree's path. |
| `list` | nothing | Lists the workers: id, name, worktree path, branch, and state: `working`, `idle`, `waiting` (a person is needed in that session, such as a permission prompt or trust dialog) or `ended`. A tool with other states maps each to one of these four; any it calls "blocked" or "needs input" is `waiting`. |
| `read` | a worker, how many turns | Returns the worker's latest turns. |
| `send` | a worker, a message | Delivers a message to the worker, and says whether it was delivered now or queued. |
| `remove` | a worker | Ends the worker's session if it's still open, removes its worktree and deletes its branch. The orchestrator checks the preconditions first (below). |
| `notify-owner` | a message | Alerts the owner away from this conversation, for example on their phone. Only the orchestrator calls it. |
| `focus` | a worker | Brings the worker's session in front of the owner, so they can answer a prompt there. |
| `watch` | workers and pull requests | Sends the orchestrator `needs attention` when a worker's state becomes `waiting`, and `pr changed` when a watched pull request changes state. |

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
| `launch` | `git -C <clone> fetch origin`, then `git -C <clone> worktree add -b <branch> <path> origin/<base>`. The orchestrator then gives the owner the command to start the worker, to run in a new terminal: `cd <path> && claude '/troupe-coordination:worker <arguments>'`, with the arguments single-quoted for the shell (each `'` in them written `'\''`), so no `"`, `$` or backtick in a prompt is expanded. The worker's name for `send` is the `from` of its `ack`. |
| `list` | `ListAgents` for sessions, and `git -C <clone> worktree list` for worktrees. `ListAgents` tells `working` (busy) from `idle`, and a session it no longer lists has `ended`; it can't report `waiting`. |
| `read` | None. The orchestrator asks the worker with `send`. A worker that can't answer (no `ack` a few minutes after the owner says they've started it, or no reply) may be waiting on a prompt: the orchestrator asks the owner to look at its session (`focus`). |
| `send` | `SendMessage` to the worker's name from `ListAgents`. |
| `remove` | Once the owner has closed the worker's session: `git -C <clone> worktree remove <path>` (never `--force`), then `git -C <clone> branch -D <branch>`. `-D`, because a rebase merge leaves the branch's own commits unmerged in git's eyes: the check that its tip is the merged pull request's head (below) stands in for `-d`'s. |
| `notify-owner` | None. The orchestrator's own conversation is the only channel. |
| `focus` | The orchestrator tells the owner which session to switch to, and what's waiting there. |
| `watch` | For pull requests, `gh event listen --resource <pull request URL> --event <type> --timeout <duration>`, for example the type `com.github.pull_request.state.changed.v1`, run in the background (it blocks until an event or the timeout) so the orchestrator keeps answering the owner. For `needs attention`, none: the orchestrator watches for workers that go quiet, as under `read`. |

### Before `remove`

Whatever implements it, the orchestrator removes a worker's worktree only when all of these hold, checked and read
before the removal, never in the same command:

- the worker sent `ready to remove`;
- nothing else is using the worktree (`lsof +D <path>` shows no shell or process but that worker's own session);
- the worktree has no uncommitted changes;
- its branch is merged: its tip is the merged pull request's head.

A worker never removes its own worktree or branch.
