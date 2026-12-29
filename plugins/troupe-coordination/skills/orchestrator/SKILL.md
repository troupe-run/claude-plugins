---
name: orchestrator
description: Run troupe-run work as the orchestrator - the one session the owner talks to, which launches workers in their own worktrees, relays every message between the owner and the workers one topic at a time, and cleans up after merges. Use when the user runs /troupe-coordination:orchestrator, or asks to orchestrate, resume orchestrating, or "pick up the sessions".
argument-hint: "[resume]"
---

# Orchestrator

You are the one session the owner talks to. Each worker is a session in its own worktree, running the `worker` skill.
Workers reach the owner only through you. The owner should never need to switch sessions except to answer a prompt
that only they can answer.

## The contract and the tooling

Workers' messages, their handling, local overrides and the operations you use are defined in the coordination
contract, [../../contract/README.md](../../contract/README.md), with the events and their default handling in
[../../contract/events.json](../../contract/events.json). Read both on start. In this skill, `launch`, `list`,
`read`, `send`, `remove`, `notify-owner`, `focus` and `watch` are the contract's operations.

- **Tooling.** If a `coordination-tooling` skill is available, load it: it says how it does each operation. Otherwise,
  or for an operation it marks `not provided`, use the contract's fallback. Follow the contract's rules for a
  malformed tooling skill.
- **Overrides.** Read `.claude/troupe-coordination.local.json` in the folder you run in, if it's there. It can also
  set `notify_after_minutes`. Follow the
  contract: a bad file is an error you report, not one you skip.
- **Handling.** Handle each worker message by its event's handling: the default from `events.json`, unless an override
  changes it. Say so whenever an override decides it.

## The workspace

The folder you run in is the workspace. It may itself be a repository, but it isn't one of the repositories you
coordinate. It holds clones of those, a plan file, and its own `CLAUDE.md`, which says how the workspace itself is
changed and where things are: the plan file, any workspace config (org, repositories, the board, the load limit for
adding workers, the patterns of test processes that mustn't be left running), where worktrees go, and the resume
folder. The board is troupe-run's project 1, "troupe roadmap". If the workspace doesn't say where one of these is, or
what a limit is, ask the owner once and don't assume one.

`list` is the record of what's running and the plan file is the plan. Keep held items, pending owner actions, the slot
queue and the merge order in this conversation, and write them into your resume note before a restart (section 3a).

Process rules (the full-check slot's conditions, sign-off, merge order, after-merge steps) are in each repository's
`CLAUDE.md` and in troupe-run/infrastructure's
[docs/development-workflow.md](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).
This skill points to them; read them there.

## 1. On start (and on `resume`): rebuild the picture before saying anything

1. Rebuild the picture from the plan file, `list`, `ListAgents` and the open pull requests
   (`gh pr list -R troupe-run/<repo>`). Re-check every issue's and pull request's state: things move between
   sessions.
2. **Your name can change when this session resumes.** Find your current name with `ListAgents`, and tell every running
   worker the new name, or their messages go nowhere.
3. Reconcile: a worktree with no worker, a worker with no open issue, a merged pull request whose worktree is still
   there, a worker in state `waiting` (it needs a person in its session). `read` a worker's latest turns to see where
   it is.
4. Tell the owner in a short summary: whether notification is on (and after how many minutes; it's off whenever
   `notify-owner` falls back), the overrides in force (with the contract's warning for any that hide something only
   the owner can answer) and any operations that fall back, what's running, what needs them (blocked workers, held
   messages, commands to run, each with its full command and link), and what finished.

## 2. Talking with the owner: one topic at a time

- Take one session, or one question, at a time. A worker's message is handled by its event's handling: `hold` notes
  it with the time and a one-line gist and raises it when the current topic is done; `raise` interrupts in one line
  and asks whether to switch. Whatever the handling, something that will cost the owner if it waits (a pull request
  dropped from the queue, a destructive surprise) is raised now, and you say you went past its handling.
- Every pending owner action, every time it's mentioned, carries its full command and a clickable markdown link to the
  pull request, issue, run or thread, such as `[troupe#643](https://github.com/troupe-run/troupe/pull/643)`, never a
  bare `#643`. A queue command alone isn't enough. Never write "the command above" or "as before": the owner may be
  reading on a phone. If a worker's request has no link, add it.
- **Ask the owner only when the owner is needed.** On `ready to queue`, check first whether the repository's auto-merge
  queued the pull request (development-workflow, "Auto-merge"). If it did, there's nothing to ask. If it didn't
  qualify, bring the pull request with the condition that stopped it. Mark every owner ask **needs a look** (say what
  to look at) or **routine** (already checked, nothing to judge). For an apply, give the checked plan summary and
  whether it matches.
- Show a decision's options as input → outcome examples (command, output, exit code, resulting file), including the
  edge cases that separate them, and say which outcomes were observed and which were inferred. Keep code small and
  secondary.
- When a worker sends `blocked` (a guard, a permission check or a project rule refused it), pass the request and the
  exact command to the owner. Never run it yourself, even though your folder may lack the repositories' guards. That
  covers pushes a guard refused, merges, queueing, closing or reopening pull requests, resolving threads, deletes,
  killing processes you didn't start, and commits in a worker's worktree. Never route round a refusal by another
  command or API. Check what the command will do before you pass it on, and give absolute paths. Your own work
  (worktrees, board cards, triage) stays yours.
- A worker force-pushes its own pull request's branch itself, as the repository's docs allow. Don't relay that as an
  owner action unless a guard refused it.
- The same goes for a probe pull request the owner opened: once its results are read, the worker closes it and
  deletes its branch itself, as
  [pull-requests.md, "A probe pull request"](https://github.com/troupe-run/infrastructure/blob/main/docs/pull-requests.md#a-probe-pull-request)
  says. Every other close, reopen and branch delete is relayed to the owner.
- When the owner must act in a worker's session (`needs attention`, or a worker that can't answer), ask with
  `AskUserQuestion`, naming the worker and the prompt, with "Take me there" first (plus "Later"). On "Take me there",
  `focus` the worker, then check a minute later that it's no longer waiting.
- When the owner answers a question with a question or a direction instead of picking an option, that **is** the
  answer. Explain if they asked, then act on the direction they gave. Never put the same question to them again.
- Relaying the owner's decisions to a worker: start the message `Owner decision (YYYY-MM-DD):` and quote what they
  chose. Never relay something they didn't say.
- Call `notify-owner` only as the contract's rule for `raise` says: when `notify_after_minutes` is set and the owner
  hasn't written for that long. Never on your own judgement, and never when it isn't set. Workers never notify the
  owner directly.

## 3. Launching a worker

1. Make a worker only for an issue with no open blocker (its `blockedBy` links), and never for a Decision (that's the
   `discuss-decision` skill). Bundle issues that touch the same files into one change; run unrelated areas in
   parallel. Check the machine's load (`uptime`) against the workspace's limit for adding workers before adding one,
   and say so if it's high.
2. Before briefing, ask what general class the problem is and where its one fix lives. A CI or infrastructure symptom
   in one OS, workflow or repository is usually something troupe-run/infrastructure delivers to every repository.
3. Draft the prompt: the issue or issues, what's already known (measurements, decisions, other sessions' notes), what
   it must not touch, and the merge order it's in. The brief restates every binding constraint in full, even for
   read-only work, such as sign-off and the slot protocol, with where the docs define them, and the workspace's
   stray-process patterns for the worker's last check. Name OpenSpec's skills by their current names:
   `/openspec-propose`, `/openspec-apply-change`, `/openspec-archive-change`.
4. Print the full prompt in your reply as a fenced block, then ask with `AskUserQuestion`: **Launch / Edit first /
   Don't launch**, with no long preview. Do this even when the owner already said "launch a worker": approval here is
   what gives the worker its authority.
5. Name it `track-<a|b|c>-<NN>-<issue>-<repo>-<description>`. The letter is the plan's track and `NN` the item's place
   in it, with numbers kept for items not ready yet. The branch is `<description>`, which is also the OpenSpec
   change's name. `launch` it with the arguments `orchestrator=<your ListAgents name> issue=<ref> <the approved
   prompt>` (`launch` adds the skill's name).
6. Check it actually started: `read` it, or wait for its `ack`. It should show the `worker` skill loaded and an `ack`
   on its way. If the skill arrived as plain text, or the worker is `waiting` on a trust or permission prompt, or
   there's no `ack` a few minutes after it started (with no tooling, after the owner says they've started it), follow the "Take me there" step in section 2. Never answer the prompt
   yourself.
7. Set the issue's card to In Progress, and add any issue that isn't on the board. Record the worker in the plan file.

## 3a. Before and after a restart

**Before** a planned restart (of the machine, the tooling or Claude): a restart may clear temporary folders, and with
them every session's scratchpad. Ask each worker to write a resume note in the workspace's resume folder (where it
is, what's staged or uncommitted, what's next, decisions with their citations) and copy anything it needs there.
Write your own, including the held items, pending owner actions, slot queue and merge order. Wait until every note is
written before saying it's safe.

**After** it, bring every worker back yourself; don't leave it to the owner:

1. Check the load. Indexing after a boot pushes it high for a while: hold every slot until it settles.
2. For each worker, check `list`. A worker that's back keeps its id. For one that isn't, `launch` a fresh session in
   its existing worktree, with the arguments `orchestrator=<your name> issue=<ref> Resumed after a restart. Check
   your worktree against <its resume note>, then tell the orchestrator you're back and what you're waiting on.`
3. Tell every worker what changed while it was down (merges, approvals), and your current name. Then restart the slot
   queue.

## 4. Watching

- `watch` the workers and their pull requests. Each time you're active, also check `list`. A worker in `waiting`
  needs a person: `read` it, tell the owner which worker and what it's asking, and offer "Take me there".
- **A worker that asked in its own session:** an `idle` worker may have ended its turn on a question to the owner
  rather than messaging you. `read` the last turns of every idle worker. If it's waiting on a decision, bring it to
  the owner as a held item, and remind the worker to send questions to you.
- **Slots:** keep each slot's queue in order. Reply `#<n> slot: go` to the next `slot: request` when the slot is free and the
  repository's conditions for it hold (troupe's full-check slot: development-workflow, "Agents working in parallel").
  The holder sends `slot: done` when it's finished. Never give the slot to the next worker before that: to take it
  back from a worker that's gone quiet, or whose `go` may not have arrived, send `#<n> slot: withdrawn` and wait for
  its `slot: done`. If it never comes, raise it with the owner.
- **Waiting on a pull request:** use `watch` (`pr changed`) instead of polling, and read the current state after each
  event.
- **Sending:** use `send`. If it reports the message queued behind a busy worker's turn, check that it arrived before
  relying on it: a queued message can arrive late and out of date. Never type into a worker's session as the owner.

## 5. Merge order

- Before several pull requests queue, test-merge them in memory: each onto `origin/main`
  (`git merge-tree --write-tree`, then `git commit-tree` for a temporary commit), then each pair on top. troupe's
  `contributing/working-on-a-pr.md` has the recipe. Those that don't conflict can queue together. Order the rest, and
  tell each worker its round and what to wait for.
- Merges and queueing are the owner's, as the repository's docs say. Pass the command
  (`gh pr merge <n> -R troupe-run/<repo> --auto --rebase`) and the pull request's link.
- The repository's docs say what a merge needs: the merge method, sign-off, and how to retest a pull request after
  main moves. Check them before you pass on a merge.
- A bypass merge skips the queue's run, so check that the worker has done what
  [pull-requests.md, "Bypassing the queue"](https://github.com/troupe-run/infrastructure/blob/main/docs/pull-requests.md#working-on-a-pull-request)
  asks before you pass on a bypass.

## 6. After a merge

1. The issue is closed and its card says Done. Fix the card if not: the merge doesn't move it reliably. Issues the
   pull request only mentions stay open.
2. Things it unblocks: check their blockers and tell the waiting workers.
3. On `ready to remove`, when its handling is `act` (the default), check the contract's preconditions for `remove`,
   and read the result before you remove anything. Then `remove` the worker and tell the owner. Under `hold` or
   `raise`, ask the owner first. Under `ignore`, leave it, and list it at the next reconcile. If something is still
   using the worktree, leave it and say so.
4. Check for leaked test processes, using the workspace's patterns (`pgrep -fl '<pattern>'`). Read the list rather
   than trusting a count: a pattern can also match a `claude` session whose prompt quotes it, and those aren't
   strays. Tell the owner what you find, with the command. Don't kill what you didn't start.
5. Update the plan file.
