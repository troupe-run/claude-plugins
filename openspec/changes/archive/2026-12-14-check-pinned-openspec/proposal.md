# Proposal

## Why

CI's guard validates OpenSpec strictly with the version `.github/workflows/guard.yml` pins (`OPENSPEC_VERSION`), but
`scripts/check.py` runs no OpenSpec validation, and `scripts/check-paths.toml` skips the check entirely for a commit
that stages only `openspec/`. So a change can pass every local check and then fail the guard (#8). troupe closed the
same gap in troupe-run/troupe#770 (troupe-run/troupe#759); this does the same here, so the repositories check OpenSpec
locally the way CI does.

## What Changes

- A new gate, `openspec strict`, in `scripts/check.py`, run by `scripts/openspec_pinned.py` (this repository's own,
  ported from troupe's). On every run it reads the pin from `guard.yml`, so there is still one pin, and validates
  every main spec and active change with exactly that version: an `openspec` on PATH that reports the pin, otherwise
  `npx --yes --prefer-offline @fission-ai/openspec@<pin>`. The report is judged by the delivered guard's own reader
  and refusal, so the failure text matches CI's.
- Anything else fails the gate, naming the pin and the fix: no Node, offline with nothing cached, another version, a
  timeout, a malformed pin. It never skips quietly and never falls back to another version.
- CI's `check` job doesn't run it and says why in its log: the guard job runs the same validation at the same pin.
  `--delivery` doesn't run it either.
- `scripts/check-paths.toml` no longer skips `openspec/**`, so an OpenSpec-only commit runs the full check, and with
  it this gate. With nothing left to skip, the declaration holds only its version.
- README's Development section says what the check now needs (Node, or OpenSpec at the pin).
- `guard.yml` and `guard.py` are unchanged: they're delivered from troupe-run/infrastructure.

## Capabilities

### New Capabilities

- `openspec-gate`: the `openspec strict` gate: strict OpenSpec validation at the guard's pinned version, its
  refusals, and leaving the validation to the guard job on CI.

### Modified Capabilities

- `quality-check`: the gate order gains `openspec strict`, and the paths declaration no longer skips `openspec/`.

## Impact

- New `scripts/openspec_pinned.py` and its tests; `scripts/check.py`'s gate list; `scripts/check-paths.toml`; the
  declaration and check tests; README.
- A local check now needs Node (for npx) or OpenSpec at the pin on PATH, and costs under a second with npm's cache
  warm (design D7). Every commit now runs the check, OpenSpec-only ones included (a few seconds).
