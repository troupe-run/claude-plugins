# coordination-contract Specification

## Purpose

The messages a worker, the orchestrator and a tooling plugin exchange, how the orchestrator handles each one and how a
person overrides that, and the operations a tooling plugin implements, so the coordination skills never name a tool.

## Requirements

### Requirement: The event table is the one definition of the messages
`plugins/troupe-coordination/contract/events.json` SHALL define every event a worker or the tooling sends, with who
sends it, its meaning and its default handling, and every message the orchestrator sends back. The skills and the
contract's README SHALL refer to it rather than define messages of their own.

#### Scenario: A worker's events
- **WHEN** the table is read
- **THEN** it defines `ack`, `status`, `slot: request`, `slot: done`, `question`, `blocked`, `ready to queue`,
  `finding` and `ready to remove` from the worker, and `needs attention` and `pr changed` from the tooling

#### Scenario: The orchestrator's replies
- **WHEN** the table is read
- **THEN** it defines `slot: go` and `slot: withdrawn` as messages from the orchestrator

### Requirement: An event line has one reading
A worker's message SHALL start with `#<n> <event>`, optionally followed by `: <detail>`, where `#<n>` is the worker's
issue (`<repo>#<n>` when it's in another repository). The event SHALL be read as the longest name in the table that the
text after `#<n> ` starts with, and a line that has no such name is an error the orchestrator reports to the worker.

#### Scenario: An event whose name has a colon
- **WHEN** a worker sends `#12 slot: request`
- **THEN** the orchestrator reads the event `slot: request` with no detail

#### Scenario: An unknown event
- **WHEN** a worker sends `#12 needs: gh pr merge 3`
- **THEN** the orchestrator replies naming the line and the valid events, and holds the text for the owner

### Requirement: A handling decides only how the owner hears
Each event SHALL have one handling: `act`, `raise`, `hold` or `ignore`. The handling SHALL change only whether, when and
how the owner hears of the event. The routine work the event's meaning describes SHALL happen whatever the handling,
except that a worktree is removed without asking only under `act`.

#### Scenario: A slot request under an override
- **WHEN** `slot: request` is overridden to `ignore`
- **THEN** the orchestrator still queues the request and replies `#<n> slot: go` when the slot is free, and doesn't
  tell the owner

### Requirement: Costly things are raised whatever the handling
Something that will cost the owner if it waits SHALL be raised at once, whatever its event's handling, and the
orchestrator SHALL say that it went past the handling, and why.

#### Scenario: A pull request dropped from the queue
- **WHEN** `pr changed` reports a worker's pull request dropped from the merge queue
- **THEN** the orchestrator raises it now, saying it went past the event's handling

### Requirement: A slot moves on only after it's given back
The orchestrator SHALL give a slot to the next worker only after the current holder's `slot: done`. To take a slot
back it SHALL send `#<n> slot: withdrawn` and wait for `slot: done`. A worker SHALL act on a `slot: go` only for its
own issue, while its request is open.

#### Scenario: A late go
- **WHEN** a worker receives `#12 slot: go` after it has already sent `slot: done`
- **THEN** it doesn't start, and reports `#12 finding: unexpected slot: go`, quoting the message

#### Scenario: A withdrawn slot still needed
- **WHEN** a worker gives a slot back after `slot: withdrawn` and still needs it
- **THEN** it sends a new `slot: request` and waits for a new `slot: go`

### Requirement: A local file overrides handlings, never silently
The orchestrator SHALL read `.claude/troupe-coordination.local.json` in the folder it runs in, when present. An event
the file names SHALL take the file's handling, and every other event its default. The orchestrator SHALL list the
overrides in force when it starts, and say so each time an override decides a handling.

#### Scenario: One override
- **WHEN** the file is `{"version": 1, "events": {"status": "ignore"}}`
- **THEN** `status` is handled `ignore`, every other event by its default, and the start summary lists the override

#### Scenario: An override that hides an owner's answer
- **WHEN** the file sets `question` to `ignore`
- **THEN** the orchestrator warns the owner at start that questions will never reach them

### Requirement: A bad override file is an error
The override file's schema SHALL be closed: `version` (the number 1) and `events` (each key a table event, each value
a handling) are required, and `notify_after_minutes` (a positive whole number) is optional. A file that breaks the
schema SHALL NOT be used in part or treated as absent: the orchestrator SHALL name the problem and the fix, and handle
no worker message until it's fixed or the owner says to run on the defaults.

#### Scenario: A misspelt key
- **WHEN** the file is `{"version": 1, "evnts": {"status": "ignore"}}`
- **THEN** the orchestrator reports `evnts` as unknown and `events` as missing, and handles no message until it's
  resolved

#### Scenario: An unknown handling
- **WHEN** the file sets `status` to `"later"`
- **THEN** the orchestrator reports the value and the four valid handlings

### Requirement: Notification is the person's own setting
Under `raise`, the orchestrator SHALL call `notify-owner` only when `notify_after_minutes` is set and the owner hasn't
written in the conversation for that long. With no setting, or with `notify-owner` falling back, it SHALL never
notify, and its start summary SHALL say notification is off.

#### Scenario: No setting
- **WHEN** the override file has no `notify_after_minutes`
- **THEN** no event ever calls `notify-owner`, and the start summary says notification is off

### Requirement: A tooling plugin implements eight operations
A tooling plugin SHALL provide a `coordination-tooling` skill that declares `Implements: troupe-coordination
operations, version 1` and maps each of `launch`, `list`, `read`, `send`, `remove`, `notify-owner`, `focus` and
`watch` to how it does it, or marks it `not provided`.

#### Scenario: An operation not provided
- **WHEN** the tooling skill marks `focus` as `not provided`
- **THEN** the orchestrator uses `focus`'s fallback, and says so once at start

#### Scenario: A malformed tooling skill
- **WHEN** two `coordination-tooling` skills are available, or one declares version 2, or one leaves out `watch`
- **THEN** the orchestrator tells the owner what it found, and launches or removes no worker until it's fixed

### Requirement: Without tooling, the skills fall back to git and SendMessage
With no tooling plugin, each operation SHALL use its fallback: git worktrees for `launch` and `remove`, `ListAgents`
and `git worktree list` for `list`, `SendMessage` for `send`, `gh event listen` in the background for pull requests
under `watch`, and none for `read` and `notify-owner`.

#### Scenario: Launching without tooling
- **WHEN** the orchestrator launches a worker with no tooling plugin
- **THEN** it makes the worktree with `git worktree add` from the base branch, and gives the owner the command
  that starts `/troupe-coordination:worker` there, with the arguments single-quoted for the shell

### Requirement: A worktree is removed only when nothing uses it
Whatever implements `remove`, the orchestrator SHALL remove a worktree only after the worker sent `ready to remove`, no
other process uses the worktree, it has no uncommitted changes, and its branch's tip is the merged pull request's
head, each checked before the removal. A worker SHALL never remove its own worktree or branch.

#### Scenario: A worktree still in use
- **WHEN** `lsof +D <path>` shows a shell in the worktree
- **THEN** the orchestrator leaves it and says so

### Requirement: The coordination skills name no tool and hold nothing personal
The `worker` and `orchestrator` skills and the contract SHALL name no terminal or workspace tool, and hold no local
path, machine name, notification preference or account detail. Process rules SHALL be pointed to, in each repository's
`CLAUDE.md` and troupe-run/infrastructure's workflow doc, not restated, except where a doc doesn't hold them yet.

#### Scenario: A process rule
- **WHEN** the worker skill needs the sign-off rule
- **THEN** it points to the repository's `CLAUDE.md` and the workflow doc rather than restating the rule
