# Proposal

## Why

The sweep before 0.8.0 (owner, 2026-12-21) found four small places where this repository's docs are behind the
docs they rely on, or wrong. Everything they waited on has merged: troupe-run/infrastructure#517 (its pull request
#534), troupe-run/troupe#710 and troupe-run/infrastructure#559. One pull request fixes all four:

- **#3:** `openspec/config.yaml` says to act on Claude's review findings "by its tier" but never says what the tiers
  ask. The development-workflow spec asks every governed repository's context to say it, as infrastructure's does.
- **#4:** the `worker` and `orchestrator` skills restate process rules that infrastructure's
  `docs/pull-requests.md` and troupe's `contributing/flake-hunt.md` now hold. The coordination-contract spec says the
  skills point to process rules rather than restating them.
- **#11:** the `worker` skill lists closing pull requests and deletes as the owner's alone, without the one exception
  the owner made (2026-12-14, #559): a worker closes a probe pull request the owner opened, and deletes its branch.
- **#12:** `scripts/openspec_pinned.py`'s docstring gives OpenSpec's length change backwards ("2.3.0 accepts a
  requirement over 500 characters that 2.0.0 refuses").

## What Changes

- **#3:** `openspec/config.yaml`, "Working": the review line says how each tier is acted on: fix or answer every
  must-fix and nit, resolve only nits, and raise decisions and disputed must-fixes with the owner. The review resolves
  its own must-fixes, and its own nits once a push has fixed them, so a nit fixed by a push needn't be resolved by
  hand.
- **#4:** `worker` skill: the `gh event listen` sentence points to pull-requests.md, "Waiting on GitHub", and the
  flake-hunt numbers give way to a pointer to troupe's `contributing/flake-hunt.md` ("never generate load yourself"
  stays). `orchestrator` skill, section 5: the bypass-merge sentence points to pull-requests.md, "Bypassing the
  queue". PR #534's fourth item (infrastructure's "push nothing after the owner approves a plan") has nothing to
  replace: the plugin's skills don't carry that rule.
- **#11:** `worker` skill, "Who decides what": the probe-PR exception, pointing to pull-requests.md, "A probe pull
  request". `orchestrator` skill, section 2: a worker's close of a probe pull request and its branch delete aren't
  relayed as owner actions, as with its own force-push.
- **#12:** the docstring drops the parenthetical example, matching website's copy of the script.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. coordination-contract's "The coordination skills name no tool and hold nothing personal" already says process
rules are pointed to; this brings the skills into line with it. The other edits are a project config line and a
docstring. The change sets `skip_specs: true`.

## Impact

- `openspec/config.yaml` (context only: every artifact's instructions carry it).
- `plugins/troupe-coordination/skills/worker/SKILL.md` and `plugins/troupe-coordination/skills/orchestrator/SKILL.md`:
  the troupe-coordination plugin's next release notes them under Documentation. troupe-run/infrastructure#518 (#637
  to #640) will move the orchestrator onto these skills, so they must stay accurate; none of #518's work is done here.
- `scripts/openspec_pinned.py`: docstring only, no behaviour change. troupe's copy has the same wrong example;
  that's troupe's to fix.
