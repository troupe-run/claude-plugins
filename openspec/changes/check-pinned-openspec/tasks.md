# Tasks

## 1. The gate

- [ ] 1.1 Add `scripts/openspec_pinned.py`, ported from troupe's (design D1-D6), with a clear refusal when
  `scripts/guard.py` is missing. Verify: `uv run scripts/openspec_pinned.py` passes on this branch, naming 2.0.0 and
  the item count.
- [ ] 1.2 Add `scripts/tests/test_openspec_pinned.py`, ported from troupe's to `unittest`, with stand-in executables:
  every pin shape, PATH versus npx, each refusal, a later version on PATH giving way to npx at the pin, a timeout, the
  CI note, and a missing guard. Verify: the tests pass, and each fails when its behaviour is broken by hand.
- [ ] 1.3 Add `openspec strict` to `scripts/check.py`'s gates, after the catalogue and before the audit, in both
  gate lists, not in `--delivery`; update the module docstring and `scripts/tests/test_check.py`'s order tests.
  Verify: the check tests pass.

## 2. Every commit runs the check

- [ ] 2.1 Reduce `scripts/check-paths.toml` to `version = 1` with its comment saying why (design D7), and update
  `scripts/tests/test_declarations.py`: the declaration holds only its version, and the guard gives an OpenSpec-only
  commit the full check. Verify: the declaration tests pass.

## 3. Docs

- [ ] 3.1 README's Development section: the check needs Node or OpenSpec at the guard's pin, what the gate costs, and
  that it works offline once cached. Verify: `scripts/tests/test_repository.py` passes.

## 4. Verification

- [ ] 4.1 End to end with OpenSpec 2.4.0 on PATH: a requirement over 500 characters in an active change fails the gate
  with the guard's message naming OpenSpec 2.0.0 and the requirement; without it the gate passes. Record the output in
  the PR.
- [ ] 4.2 `uv run scripts/check.py` passes in full (taking the slot through the coordinator).
