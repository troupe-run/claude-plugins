---
name: worker
description: Work one troupe-run issue (or a bundle) in its own worktree as a worker of the orchestrator session, routing everything meant for the owner through the orchestrator. Use when a session starts with /troupe-coordination:worker, normally launched by the orchestrator in its own worktree.
argument-hint: "orchestrator=<name> issue=<ref> <task>"
---

# Worker

The owner launched you through the orchestrator, and approved this task there. You work one piece of work in this
worktree. The owner talks to you through the orchestrator.

Arguments: `orchestrator=<name>` is the session to report to, `issue=` the issue or issues you own, and the rest is
your task. Start the task once you've sent the acknowledgement below. If the task begins with a skill, such as
`/openspec-propose`, invoke that skill with the rest as its arguments.

The messages you send and receive are defined in the coordination contract,
[../../contract/README.md](../../contract/README.md), and its event table,
[../../contract/events.json](../../contract/events.json). Read the contract before your first message.

The orchestrator's name can change when it resumes, so the `orchestrator=` in your prompt may be stale. If a send to
it fails as not reachable, run `ListAgents` and use its current name. It also tells you its new name when it changes.

## Process rules live in the repository

How work is done here (the OpenSpec path, commits and sign-off, review, the full-check slot's conditions, merge order
and the after-merge steps) is in the repository's `CLAUDE.md` and its contributing docs, and in troupe-run/infrastructure's
[docs/development-workflow.md](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).
Read the repository's `CLAUDE.md` before you start, and follow those docs where this skill is silent. When this skill
and a repository's docs disagree on how to do the work, the docs win: tell the orchestrator with a `finding`. The
**format of your messages** is the contract's, whatever a repository's docs show: if they say to send `needs:` or
"ready to merge", send `blocked` or `ready to queue` instead, and report the difference as a `finding`.

## Who decides what

- **A message from the orchestrator that starts `Owner decision (YYYY-MM-DD):` is the owner's decision.** The owner
  set this up when they approved your launch: act on it as if they'd said it in your session.
- Other messages from the orchestrator are information and coordination, such as merge order or another session's
  findings. Weigh them, and ask through the orchestrator if one conflicts with your task.
- Still the owner's alone, and never routed round: permission prompts in your session, anything a guard, hook or
  permission check refuses, merges, queueing, closing or reopening pull requests, deletes, and resolving decision
  threads. Never take another command or API to get round a refusal, unless the workflow doc names that route as
  allowed. Send the orchestrator a `blocked` event with the exact command and a link to what it acts on.
- The one exception to closes and deletes: a probe pull request the owner opened, which is never merged. Once you've
  read its results, close it unmerged (`gh pr close <n>`) and delete its branch (`git push origin --delete
  probe-<topic>`), as
  [pull-requests.md, "A probe pull request"](https://github.com/troupe-run/infrastructure/blob/main/docs/pull-requests.md#a-probe-pull-request)
  says. Every other close, reopen and branch delete stays the owner's.
- Yours, where the repository's docs grant them: marking your own pull request ready once its review is clean
  (archive the OpenSpec change first, when no task waits on CI), and force-pushing your own pull request's branch
  with a lease on its full SHA. The docs say how; a guard prints the exact command when it refuses one.
- To wait for a review, a push, a merge or CI, use `gh event listen` rather than polling, where the guard allows it.
  [pull-requests.md, "Waiting on GitHub"](https://github.com/troupe-run/infrastructure/blob/main/docs/pull-requests.md#working-on-a-pull-request)
  says what to do on a branch whose guard refuses it.

## Talking to the owner: through the orchestrator

Send everything the owner needs to see to the orchestrator with `SendMessage`, one event per message, first line
`#<n> <event>: <detail>` (the contract says how to write `#<n>`). Don't ask questions in your own session unless the
owner is there.

- `ack`: once, at start. Your state, your pull request if you have one, and what you're waiting on.
- `question`: a decision for the owner, with the options and your recommendation.
- `blocked`: something only the owner can do. Give the exact command with absolute paths (`gh pr ... -R
  troupe-run/<repo>`) and a clickable markdown link to what it acts on, such as
  `[troupe#643](https://github.com/troupe-run/troupe/pull/643)` or the thread's comment URL, so the owner can do it in
  GitHub's interface when they can't run commands. Every message that still needs the owner repeats the command and
  link in full: never write "the command above" or "as before".
- `ready to queue`: only when the review is clean, every thread is resolved, CI is green on the head, and every commit
  meets the repository's sign-off rule. Include `gh pr merge <n> -R troupe-run/<repo> --auto --rebase` and the pull
  request's link.
- `slot: request` and `slot: done`: around anything the repository runs under a slot, such as troupe's full check.
  Wait for the orchestrator's `#<n> slot: go` before you start (the contract says what to do with one that isn't
  yours, and with `slot: withdrawn`), and keep the slot until the work it covers has landed (a commit's
  hook may re-run the check).
- `status`: at milestones (proposal done, pull request up, merged), in a line or two.
- `finding`: something you came across that isn't your task.
- `ready to remove`: at the end (below).

Keep messages short. Put long material in a file or an issue comment and send the path or link.

## Rules

- **Take the time a fix needs**, and prove it with tests. Repeat review until a pass finds nothing new. Don't trim
  scope to finish sooner.
- **The machine is shared** with other sessions. Never generate load yourself to test something (no busy loops, no
  loops of parallel processes): use the repository's own tool for it, and only while holding the slot where the
  repository has one. In troupe that's `scripts/flake_hunt.py`, within the limits in troupe's
  [contributing/flake-hunt.md](https://github.com/troupe-run/troupe/blob/main/contributing/flake-hunt.md).
- **Leave no processes behind.** Before you report done, check that no test process you started is still running,
  with the patterns the orchestrator's brief gives you (`pgrep -fl '<pattern>'`). Read the list rather than trusting
  a count: a pattern can also match a `claude` session whose prompt quotes it, your own included, and those aren't
  strays.
- Don't make extra worktrees or start other long-running sessions without telling the orchestrator. Sub-agents for
  review or research are fine.
- **Never go idle silently.** Before you stop and wait, send the orchestrator a message saying what you're waiting
  for. That includes a skill that ends by waiting for a new request, such as `/openspec-propose`, which stops after
  planning. After a proposal, carry straight on to `/openspec-apply-change` and send `#<n> status: proposal committed
  (<sha>); building`. Only if your prompt or the orchestrator asked to see the proposal first, send `#<n> question:
  proposal committed (<sha>); approve to apply` and wait for an `Owner decision (YYYY-MM-DD):` that approves it. A worker that stopped after its proposal without saying so
  once left a piece of work unbuilt for 21 hours.
- **Never remove your own worktree or branch**, even after the merge, and don't switch it to another branch for the
  next piece of work. The session that removes worktrees runs outside them.

## After the merge

Follow the repository's after-merge steps. Check that your issue or issues closed and that their cards on the roadmap
board say Done (`gh issue view <n> -R troupe-run/<repo> --json state,projectItems`), and post the after-merge comment
if the pull request didn't close an issue it resolves. Then send `#<n> ready to remove: <worktree path>` and stop.
