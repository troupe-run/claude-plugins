# Design

## Context

See proposal.md for why. infrastructure's `docs/delivery-preview.md`, "Testing a delivered script in a target", says
a target's test builds a delivered sentence through an exported constant, through a function called with the test's
own values, or by calling the delivered function the target wraps, naming `guard.openspec_strict(..., run=<the test's
runner>)` for `openspec_pinned.py`. Machine contracts (exit codes, flags) may still be asserted as written.

## Goals / Non-Goals

**Goals:** no claude-plugins test copies a delivered sentence, so the delivered-wording rule names none, and a
rewording of the guard's openspec-strict text at its source passes this repository's delivery preview.

**Non-Goals:** no change to `scripts/openspec_pinned.py` or any delivered file. No change to how `openspec_pinned.py`'s
own sentences are tested.

## Decisions

- **D1. The expected output comes from the guard called with the gate's own inputs.** A test helper calls
  `guard.openspec_strict` on the test's root with `guard.OpenSpecScope(everything=True)` and
  `openspec_pinned.pinned_runner(PIN, ...)` over a fresh stand-in with the same answers, so the gate's own run's
  calls (which other assertions count) aren't mixed with the expectation's. The test then expects each note, and the
  decision's `text()` when it refuses, in the gate's output. This tests what this repository owns: that the gate
  hands the guard the whole tree and the pinned runner, and prints what the guard says.
- **D2. Meaning is still checked with the test's own values.** Building the expectation from the guard alone would
  pass even if the guard judged the wrong thing, so each test also checks the facts it set up, in the decision or the
  notes: the version (`PIN`), the item counts it fed in, the failing change's name and file, and the fixture's
  "too long" message. These are values, not sentences.
- **D3. The whole class.** Every claude-plugins test was run through the delivered rule (`guard.wording_copies` over
  every tracked file); only line 187 is flagged, as lines 220-223 and 291 are shorter than 5 copied words. They copy
  the guard's wording all the same, so they're built from the guard too.
