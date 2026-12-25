# Tasks

## 1. Build the guard's wording from the guard

- [x] 1.1 In `scripts/tests/test_openspec_pinned.py`, add a helper that runs `guard.openspec_strict` with the gate's
  inputs over a fresh stand-in, and use it in the passing test (line 187): expect its note in the output, and the
  version and item counts in that note. Verify with `uv run --script scripts/check.py` (or the test module alone)
- [x] 1.2 The too-long test (lines 220-223): expect `decision.text()` in the output, `decision.rule ==
  guard.OPENSPEC_RULE` and `decision.refused`, and the change's name, its file and the fixture's message in the
  decision. Verify as 1.1
- [x] 1.3 The unreadable-report test (line 291): the same, with the version and the runner's error output in the
  decision. Verify as 1.1
- [x] 1.4 Each new assertion fails when it should: break the gate (drop its notes, or its decision text) by hand and
  see the tests fail, then restore it. Verify with the failing run's output

## 2. Done when

- [x] 2.1 The delivered rule names no claude-plugins test: `guard.wording_copies` over every tracked file finds none
- [x] 2.2 `uv run scripts/check.py --delivery` passes
- [x] 2.3 From an infrastructure checkout, a delivery-preview replay with the openspec-strict note reworded passes:
  `scripts/delivery_preview.py run --target claude-plugins --target-dir <this worktree>`

Evidence for 2.3 (2026-12-25): from a throwaway clone of infrastructure at origin/main 33375d72, with one local commit
rewording openspec-strict's note ("validated N of M" to "judged N out of M") and refusals ("fail OpenSpec's strict
validation", "couldn't read OpenSpec V's result", "with OpenSpec V and fix"), `delivery_preview.py run --target
claude-plugins --from <that commit> --target-dir <this worktree>` passed (178 tests). The same replay with
`--target-ref main` failed in the three tests this change rewrites.
