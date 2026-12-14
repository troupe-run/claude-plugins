# Spec Delta

## MODIFIED Requirements

### Requirement: The check runs every gate in a fixed order
`uv run scripts/check.py` SHALL run, in this order: its own tests, the complexity and size gates once the delivered
`scripts/quality_gates.py` is present, the catalogue validation, the OpenSpec gate (spec: openspec-gate), and the
dependency audit on CI's leg once the delivered module is present. It SHALL need only uv, plus Node or OpenSpec at the
guard's pin for the OpenSpec gate, and no Python package beyond those its inline metadata names.

#### Scenario: Every gate passes before the delivery
- **WHEN** a contributor runs `uv run scripts/check.py` in a checkout with no `scripts/quality_gates.py`
- **THEN** the check's tests, the catalogue validation and the OpenSpec gate each run once, in that order, each
  reported as passed with its time, a line says the delivered gates don't run yet, and the command exits 0

#### Scenario: Every gate passes after the delivery
- **WHEN** the check runs in a checkout that has `scripts/quality_gates.py`, outside CI's leg
- **THEN** the check's tests, complexity, size, the catalogue validation and the OpenSpec gate run in that order, and
  the audit doesn't

#### Scenario: CI's leg runs the audit
- **WHEN** the check runs under GitHub Actions with `QUALITY_GATES_LEG=true` and `scripts/quality_gates.py` present
- **THEN** the audit runs after the OpenSpec gate

## REMOVED Requirements

### Requirement: Paths no gate reads skip the check
**Reason**: The OpenSpec gate reads `openspec/`, so no path is left that no gate reads. Skipping `openspec/**` would
let an OpenSpec-only commit bypass the validation CI's guard runs.
**Migration**: None. Every commit now runs the full check, which takes a few seconds.

## ADDED Requirements

### Requirement: Every commit runs the full check
`scripts/check-paths.toml` SHALL declare `version = 1` and nothing else: no `skip` group and no scopes, so the guard
runs the full check before every commit.

#### Scenario: An OpenSpec-only commit
- **WHEN** a commit stages only files under `openspec/`
- **THEN** the declaration says the full check is needed

#### Scenario: A commit that touches a skill
- **WHEN** a commit stages a `SKILL.md`
- **THEN** the declaration says the full check is needed
