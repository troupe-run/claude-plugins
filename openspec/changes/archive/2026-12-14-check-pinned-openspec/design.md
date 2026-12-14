# Design

## Context

The guard's `openspec-strict` rule lives in the delivered `scripts/guard.py`. On GitHub, `guard.yml` installs
`@fission-ai/openspec@${OPENSPEC_VERSION}` (2.0.0 today) and the guard runs
`openspec validate --all --strict --json --no-interactive`, reads the report (`read_openspec_report`) and refuses with
one message naming each failing requirement (`openspec_refusal`). `guard.openspec_strict(root, scope, run, notes)`
takes the function that runs OpenSpec as a parameter. This repository's copy of that part of `guard.py` is identical
to troupe's (compared on 2026-12-14), so troupe's `scripts/openspec_pinned.py` (troupe-run/troupe#770) fits it
unchanged.

Locally, nothing runs it: `scripts/check.py` has no OpenSpec gate, and `scripts/check-paths.toml` skips the whole
check for a commit that stages only `openspec/**`. `guard.yml` and `guard.py` are delivered, so neither changes here.
The check's tests are `unittest` (not pytest, as in troupe) and run with `python -m unittest discover -s scripts/tests`.

Measured on the owner's Mac (2026-12-14, OpenSpec 2.4.0 on PATH, npm cache warm, this repository's 7 items):

| What | Time |
|---|---|
| `npx --yes --prefer-offline @fission-ai/openspec@2.0.0 --version`, cached | 0.8 s |
| `npx --prefer-offline ...@2.0.0 validate --all --strict --json`, cached | 0.75 s |
| `openspec validate --all --strict --json` on PATH | 0.2 s |
| cached, with npm forced offline (`npm_config_offline=true`) | works, 2.0.0, 0.5 s |
| a version npm doesn't have | exits non-zero, `notarget` |

troupe measured the first fetch after a pin moves at 1.5 s.

## Goals / Non-Goals

**Goals:**

- A change CI's guard would refuse for OpenSpec's strict validation is refused by the local check first, with the
  same message.
- One pin: the version is read from `guard.yml` on every run.
- Never validate with a version other than the pin, and never skip quietly.
- Match troupe's gate, so the two repositories' gates behave and read the same.

**Non-Goals:**

- The guard's other GitHub-only rules: not asked for.
- Changing `guard.yml` or `guard.py`: delivered, and nothing here needs them changed.
- Delivering the gate from troupe-run/infrastructure for every repository: a possible follow-up; each repository's
  `check.py` is its own today.

## Decisions

### D1. Port troupe's script, reusing the guard's reading and refusal

`scripts/openspec_pinned.py` is troupe's, with only inline script metadata (so `uv run` picks Python 3.14), a note
that it's a copy, and the missing-guard refusal below added. It reads
the pin, finds a runner for exactly that version, and calls
`guard.openspec_strict(root, guard.OpenSpecScope(everything=True), run, notes)`. So the JSON reading, the exit-status
cross-check and the refusal text are the guard's own and arrive by delivery. Keeping it the same as troupe's file means
a fix to one can be copied to the other.

Alternative: run `guard.py ci` locally. Rejected, as in troupe: it needs a git range and a token, and judges commit
messages.

If `scripts/guard.py` is missing, the gate fails naming it and that it's delivered from troupe-run/infrastructure,
rather than failing with an import traceback. That can't happen in a checkout of main, but the check already copes
with a missing delivered file (`quality_gates.py`), so this one refuses clearly too.

### D2. Everything in scope

The gate validates every main spec and active change (`everything=True`). It costs the same as a narrower scope, and
main passed in full, so anything that fails is something on this branch.

### D3. Reading the pin

As troupe: `guard.yml` is read as text, every line matching `^\s*OPENSPEC_VERSION:` is a pin, exactly one must exist,
and its value (quotes and a trailing comment removed) must be `<major>.<minor>.<patch>`. Anything else fails naming
`.github/workflows/guard.yml` (the guard's own constant, `guard.OPENSPEC_PIN`), what it found, and that the file is
delivered from troupe-run/infrastructure.

### D4. Finding the pinned version: PATH first, then npx, offline first

1. An `openspec` on PATH whose `--version` prints exactly the pin runs the validation.
2. Otherwise `npx --yes --prefer-offline @fission-ai/openspec@<pin>`, after its `--version` has printed exactly the
   pin.
3. Otherwise the gate fails naming the pin and the fixes (install Node, or `npm install --global
   @fission-ai/openspec@<pin>`; offline, run once online), with the end of npm's error when npx ran.

Every call runs with `OPENSPEC_TELEMETRY=0`, `DO_NOT_TRACK=1` and no `GITHUB_TOKEN`, as the guard's do.

### D5. Limits

A PATH run gets the guard's `OPENSPEC_TIMEOUT_SECONDS` (60 s); npx gets 180 s, since its first run after a pin move
downloads the package. A timeout is a failure naming the command and the limit.

### D6. Where it sits, and where it doesn't run

The gate is `("openspec strict", [sys.executable, "scripts/openspec_pinned.py"])`, after the catalogue validation and
before the audit, in both the before- and after-delivery gate lists. `--delivery` doesn't run it: infrastructure's
delivery preview runs only the check's own tests, and those include the gate's unit tests.

On GitHub Actions (`GITHUB_ACTIONS=true`) the gate prints `openspec strict: not run on CI; the guard job validates
OpenSpec at the same pin.` and passes. The guard job is a required check that runs the identical validation with the
identical version; CI's `check` job has no Node set up, and would fetch the package on every run. The line is printed,
so the skip isn't quiet.

### D7. Every commit runs the full check

`scripts/check-paths.toml` skipped `openspec/**` because no gate read it. Now one does, and an OpenSpec-only commit
is exactly the commit this gate exists for, so the skip goes. Nothing else was skipped, and the repository declares no
scopes, so the declaration is just `version = 1`, and the guard runs the full check before every commit. The full
check takes a few seconds here. The tests that pinned the old skip change with it: the declaration test now checks
for `version = 1` alone, and the guard test checks an OpenSpec-only commit gets the full check.

Alternative: a `[scopes.openspec]` scope running only this gate. Rejected: `check.py` takes no `--scope` here (spec:
quality-check), and adding scopes for a check that takes seconds isn't worth the machinery.

### D8. What it costs the local check

- **Which runs:** every local `scripts/check.py`, so every commit's check (OpenSpec-only commits included, D7), and a
  contributor's own run. Not `--delivery`, not CI's `check` job.
- **Time:** about 0.5–0.8 s per run with npm's cache warm (0.2 s with the pin on PATH), against a check of a few
  seconds. The first run after a pin move fetches once (about 1.5 s on a good connection).
- **npx cache:** npm's own (`~/.npm/_npx` and `~/.npm/_cacache`), shared by every worktree and repository on the
  machine, troupe's included: once one has fetched the pin, the others don't. The gate writes nothing in the
  repository.
- **Offline:** works once the pin is cached (`--prefer-offline` never asks the registry for a cached exact version);
  with nothing cached it fails, naming the pin and the fix.
- **New requirement:** a contributor needs Node (for npx) or OpenSpec at the pin on PATH. Anyone proposing a change
  already has both (README); the check's failure names what to install.

## Risks / Trade-offs

- [A contributor without Node can't commit until they install it, or the pin] → Accepted: the guard already needs it
  on GitHub, and the refusal says exactly what to install. Running without it would bring the gap back.
- [npm's cache is cleared or corrupt] → npx fetches again online; offline it fails with the fix.
- [OpenSpec's JSON report changes shape at a pin move] → The guard's reader refuses an unreadable report, so the gate
  fails rather than passes.
- [A delivery changes the reused guard functions' signatures] → The gate's unit tests call them through the real
  `guard.py`, and infrastructure's delivery preview runs the check's own tests (`--delivery`), so the delivery fails
  before it lands.
- [This file and troupe's drift apart] → D1 keeps them the same file but for three small additions, so a diff shows
  any drift.
