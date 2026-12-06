# quality-check Specification

## Purpose

One command, `uv run scripts/check.py`, runs every gate on a contributor's machine, in the guard's commit hook and in
CI, so the three can't diverge. The guard quotes its failure line.

## Requirements

### Requirement: The check runs every gate in a fixed order
`uv run scripts/check.py` SHALL run, in this order: its own tests, the complexity and size gates once the delivered
`scripts/quality_gates.py` is present, the catalogue validation, and the dependency audit on CI's leg once the
delivered module is present. It SHALL need only uv, and no Python package beyond those its inline metadata names.

#### Scenario: Every gate passes before the delivery
- **WHEN** a contributor runs `uv run scripts/check.py` in a checkout with no `scripts/quality_gates.py`
- **THEN** the check's tests and the catalogue validation each run once, in that order, each reported as passed
  with its time, a line says the delivered gates don't run yet, and the command exits 0

#### Scenario: Every gate passes after the delivery
- **WHEN** the check runs in a checkout that has `scripts/quality_gates.py`, outside CI's leg
- **THEN** the check's tests, complexity, size and the catalogue validation run in that order, and the audit doesn't

#### Scenario: CI's leg runs the audit
- **WHEN** the check runs under GitHub Actions with `QUALITY_GATES_LEG=true` and `scripts/quality_gates.py` present
- **THEN** the audit runs after the catalogue validation

### Requirement: The check stops at the first failure and names it
When a gate fails, the check SHALL run no later gate, SHALL print `check: <gate> failed` followed by the gate's exit
code and time, and SHALL exit with that gate's non-zero exit code.

#### Scenario: A gate fails
- **WHEN** the check's own tests fail
- **THEN** no later gate runs, the output's last line starts with `check: check.py tests failed`, and the exit code is
  the tests' exit code

### Requirement: The check refuses arguments and settings it doesn't take
The check SHALL take only `--base <rev>` and `--delivery`, and not both together. Any other argument, including
`--scope`, SHALL be refused with a usage error and a non-zero exit before any gate runs. A `QUALITY_GATES_LEG` that is
set to anything but `true`, or set outside GitHub Actions, SHALL stop the check with a line naming the variable and
the fix.

#### Scenario: An unexpected argument
- **WHEN** a contributor runs `uv run scripts/check.py --scope docs`
- **THEN** it exits non-zero with a usage error and runs no gate

#### Scenario: --delivery with --base
- **WHEN** the check is run with `--delivery --base main`
- **THEN** it exits non-zero, saying `--delivery` takes no `--base`, and runs no gate

#### Scenario: A malformed leg variable
- **WHEN** `QUALITY_GATES_LEG` is `yes`
- **THEN** the check exits non-zero with a line naming `QUALITY_GATES_LEG`, its value and the fix, and runs no gate

### Requirement: The delivery entry point runs the fast checks
`uv run scripts/check.py --delivery` SHALL run the check's own tests and nothing else. It SHALL measure nothing
against a base and leave git's configuration alone.

#### Scenario: Infrastructure's delivery preview
- **WHEN** infrastructure's preview writes the delivered files over this repository's `main` and runs
  `uv run scripts/check.py --delivery`
- **THEN** only the check's own tests run, no git configuration is written, and the exit code is theirs

### Requirement: CI runs the same check
CI's `check` job SHALL run `uv run scripts/check.py` for every merge group and for every pull request that isn't a
draft, on each update and when it's marked ready for review, and SHALL NOT run any gate as a separate step.

#### Scenario: A pull request marked ready
- **WHEN** a draft pull request is marked ready for review
- **THEN** the `check` job runs, its gate output comes from `scripts/check.py`, and it fails exactly when the check
  fails

#### Scenario: A draft pull request
- **WHEN** a draft pull request is updated
- **THEN** the `check` job doesn't run

#### Scenario: A merge group
- **WHEN** the merge queue builds a merge group
- **THEN** the `check` job runs the check against the merge group's base

### Requirement: The check turns the git hooks on once the guard is present
When `scripts/guard.py` exists and the working tree is a git checkout, a full check SHALL turn the repository's git
hooks on through the guard and print the guard's notice when it changed anything. When `scripts/guard.py` is absent,
or the tree isn't a git checkout, it SHALL leave git's configuration alone and still run every gate.

#### Scenario: Before the guard is delivered
- **WHEN** the check runs in a clone with no `scripts/guard.py`
- **THEN** `core.hooksPath` is unchanged and every gate runs

#### Scenario: After the guard is delivered
- **WHEN** the check runs in a git checkout that has `scripts/guard.py`
- **THEN** the guard's activation runs, its notice is printed with a `check:` prefix, and every gate runs

#### Scenario: Not a git checkout
- **WHEN** the check runs in an unpacked source archive that has `scripts/guard.py`
- **THEN** the guard's activation isn't called and every gate runs

### Requirement: Paths no gate reads skip the check
`scripts/check-paths.toml` SHALL declare `version = 1` and a `skip` group listing only `openspec/**`, and no scopes.
No file the catalogue validation reads, and no repository file the check's tests read, SHALL be under it. The delivered
size gate, which measures every changed file, is the one gate that reads it, and CI runs that on every pull request before it merges.

#### Scenario: An OpenSpec-only commit
- **WHEN** a commit stages only files under `openspec/`
- **THEN** the declaration says no check is needed

#### Scenario: A commit that touches the contributor docs
- **WHEN** a commit stages only `README.md`
- **THEN** the declaration says the full check is needed, since the check's tests read it

#### Scenario: A commit that touches a skill
- **WHEN** a commit stages a file under `openspec/` and a `SKILL.md`
- **THEN** the declaration says the full check is needed

### Requirement: The repository declares its quality-gate thresholds
`quality-gates.toml` SHALL declare `version = 1`, `[complexity]` for Python, `[audit]` and `[size]`, and SHALL NOT
declare `[coverage]` or `[mutation]`: coverage and mutation testing are off for this repository.

#### Scenario: Before the delivered module arrives
- **WHEN** the check's tests run with no `scripts/quality_gates.py`
- **THEN** a test parses `quality-gates.toml` and fails if it lacks one of those tables or declares coverage
