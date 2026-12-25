# Proposal

## Why

troupe-run/claude-plugins#24, part of troupe-run/infrastructure#658. `scripts/tests/test_openspec_pinned.py` types
the delivered guard's openspec-strict sentences into its assertions (the note a passing run gives, the refusal for a
failing item and for an unreadable report). The guard is delivered from troupe-run/infrastructure, so rewording one of
those sentences there fails this repository's delivery preview, though nothing here broke. infrastructure's
`delivered-wording` change (#673, merged as f2ed7c99 and delivered here at b5f6070) added the rule that warns about
such copies, and the exports a test needs to build the text instead. Its warning names this file's line 187.

## What Changes

- The gate's tests that reach `guard.openspec_strict` build what they expect from it: they call
  `guard.openspec_strict(root, guard.OpenSpecScope(everything=True), run=<the test's runner>, notes=notes)` with the
  same inputs as the gate, and expect each note and, for a failure, `decision.text()` in the gate's output. A failing
  case also asserts `decision.rule == guard.OPENSPEC_RULE` and `decision.refused`.
- Each such test keeps checking meaning with the test's own values: how many items were judged and the version that
  judged them, which change and file failed, and the fixture's own OpenSpec message.
- The class, not only the flagged line: every assertion in a claude-plugins test on text a delivered script writes
  goes through the script (the issue's lines 187, 220-223 and 291). Text `scripts/openspec_pinned.py` writes itself
  is this repository's own and stays asserted as written.

`scripts/tests/test_catalogue.py`'s description-length limits on the delivered OpenSpec skills are a real limit, not
wording, and stay.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The openspec-gate spec says what the gate prints; only how its tests check that changes. The change sets
`skip_specs: true`.

## Impact

- `scripts/tests/test_openspec_pinned.py` only. No script, spec or delivered file changes.
- Unblocks troupe-run/infrastructure#672 (turning the delivered-wording rule from a warning into a refusal).
