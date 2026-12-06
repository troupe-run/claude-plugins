# Proposal: give the marketplace what the guard needs to run here

## Why

troupe-run/infrastructure#494 governs this repository like troupe and website: the development-workflow guard, Claude's
review, a required CI check and auto-merge. The guard reaches a repository only once its `main` can run it (infrastructure
spec: guard-delivery, "A repository receives the guard only once it can run it"). That means an `openspec/` directory to
match branches against, a `scripts/check.py` its commit hook runs with `uv run`, and contributor docs that say what to
install. Today `main` holds a README and a licence. This change is step 1 of 2 (owner, 2026-12-06). Step 2 is the
infrastructure change that adds this repository to the guard's targets, its required checks and auto-merge, after
this one merges.

## What Changes

- **OpenSpec.** `openspec/` with the repository's context and an empty `specs/` (committed on this branch, from
  `openspec init` 2.0.0). This change is the first one in it, and the pull request archives it before merging.
- **The catalogue.** `.claude-plugin/marketplace.json`, the marketplace named `troupe-run`, with no plugins yet. The
  plugins themselves are troupe-run/infrastructure#489, which this unblocks.
- **`scripts/check.py`.** One command that runs every gate, locally, in the guard's commit hook and in CI. It checks the
  marketplace manifest, each plugin it lists, and every skill's `SKILL.md` frontmatter, and runs its own tests. Once the
  guard's files are delivered, it also runs the delivered quality gates (complexity and size, and the dependency audit
  in CI) and turns the git hooks on, as troupe's and website's do. It takes `--base` for the quality gates and
  `--delivery` for infrastructure's delivery preview.
- **`scripts/check-paths.toml`** and **`quality-gates.toml`.** The repository's own declarations, which the delivered
  guard and quality gates read: paths no gate reads (so proposing and archiving run no check), and the gates'
  thresholds, with no `[coverage]`.
- **CI.** A `check` job that runs `uv run scripts/check.py` on every pull request that's ready for review and on every
  merge group.
- **Contributor docs.** README (what to install and how to run the check) and a new CLAUDE.md (the workflow, the
  Conventional Commit and sign-off rules, how to respond to a guardrail). The org's contributing guide already covers
  this repository's licence and DCO, so there's no CONTRIBUTING.md here.

Out of scope:

- Every path the guard delivers (`.github/guard-delivery.json` in website lists them, including
  `.claude/settings.json`, `.github/dependabot.yml` and `.githooks/`). The delivery doesn't overwrite an existing file, so
  adding any of them here would break it.
- Coverage and mutation testing: the marketplace holds JSON and Markdown (owner, 2026-12-06).
- The plugins, and the contract between the skills and the tooling (#489).
- GitHub settings (required checks, rulesets, Apps, auto-merge, Dependabot): step 2, in troupe-run/infrastructure.
- A push-to-`main` CI run. `main` changes only through the merge queue, whose merge group runs `check`, and through the
  infrastructure App's deliveries, which infrastructure's delivery preview checks first.

## Capabilities

### New Capabilities

- `quality-check`: the one command that runs every gate, locally, in the guard's commit hook and in CI; what it prints
  when a gate fails; its arguments; which paths need no check; the delivered gates it runs once they arrive; and turning
  the git hooks on.
- `catalogue-validation`: what makes the marketplace manifest, a listed plugin and a skill's frontmatter valid here, and
  what the check says when one isn't.
- `contributing`: what the repository tells a contributor, person or agent: the tools to install, the path every change
  follows, and the commit rules.

### Modified Capabilities

None. `openspec/specs/` is empty.

## Impact

- New: `.claude-plugin/marketplace.json`, `scripts/check.py`, `scripts/catalogue.py`, `scripts/check-paths.toml`,
  `scripts/tests/`, `quality-gates.toml`, `.github/workflows/ci.yml`, `CLAUDE.md`, `.gitignore`.
- Changed: `README.md`.
- Contributors need uv, git, and Node with the OpenSpec CLI for proposing changes. Python and the check's two
  packages, PyYAML and lizard, come through uv.
- Part of troupe-run/infrastructure#494. Unblocks its step 2 and #489.
