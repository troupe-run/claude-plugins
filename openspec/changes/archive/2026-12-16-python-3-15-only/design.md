# Design

## Context

See proposal.md for why. CI's `check` job installs uv and runs `uv run scripts/check.py`, so the interpreter comes
from `check.py`'s inline metadata alone; there's no `.python-version` or `pyproject.toml` here. `check.py` runs the
catalogue and the pinned-OpenSpec checks as its own gates, and the delivered scripts (guard, quality gates) carry their
own metadata or `--python` flags, which infrastructure owns.

## Goals / Non-Goals

**Goals:**
- The three scripts this repository owns ask for `>=3.15`, and the check passes on 3.15.

**Non-Goals:**
- Any delivered file, including the `--python 3.14` in `.claude/settings.json`, `.githooks/*`, the workflows and
  `scripts/runner_capacity.py`. Those arrive with infrastructure#589's apply.
- Rewriting archived changes that mention 3.14. They record what was true then.

## Decisions

- **`>=3.15`, not `==3.15.*`.** It matches the form already used, and the form infrastructure#589 uses for troupe-run
  scripts. The lower bound is what keeps 3.14 out; an upper bound would break the scripts on the next release for no
  gain.
- **No new test.** The change is metadata uv reads. The check running green under `uv run`, with uv resolving a 3.15
  interpreter, is the verification, and the tasks record which interpreter it chose.

## Risks / Trade-offs

- [A pinned dependency (`lizard==1.26.1`, `pyyaml==6.0.3`) has no build for 3.15] → uv would fail to resolve, and the
  check run in the tasks shows it before anything lands. If it fails, stop and tell the coordinator rather than
  changing the pins here.
- [A contributor without 3.15 installed] → uv downloads it, as it did for 3.14.
