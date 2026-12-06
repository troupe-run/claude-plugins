# Tasks: bootstrap-guard

## 1. The catalogue

- [x] 1.1 Add `.claude-plugin/marketplace.json`: `troupe-run`, `owner.name` `troupe-run`, `plugins: []` (owner,
  2026-12-06).
- [x] 1.2 Write `scripts/catalogue.py` (design D3 to D6): the closed key sets, the manifest, entry, plugin.json and
  frontmatter rules, duplicate-key refusal for JSON and YAML, one line per problem.
- [x] 1.3 Tests in `scripts/tests/test_catalogue.py`, one per catalogue-validation scenario, each asserting the problem
  line. Verify: the tests pass, and `python scripts/catalogue.py` passes on this repository, checking the six OpenSpec
  skills once each.

## 2. The check

- [x] 2.1 Write `scripts/check.py` (design D1, D7, D11): gates, failure line, arguments, `QUALITY_GATES_LEG`,
  `--delivery`, optional quality gates and hook activation.
- [x] 2.2 Tests in `scripts/tests/test_check.py`, one per quality-check scenario, with gates injected and stand-in
  `guard.py` and `quality_gates.py`. Verify: `uv run scripts/check.py` passes, and `--scope docs` and
  `--delivery --base x` are refused before any gate.
- [x] 2.3 Add `scripts/check-paths.toml` (design D9) and its tests: the declaration's shape, no file the catalogue reads
  matches a skip entry, and the `guard.check_scope` test that's skipped until the guard is delivered.
- [x] 2.4 Add `quality-gates.toml` (design D8) and its test.
- [x] 2.5 Add `.gitignore` for Python's caches.

## 3. CI and docs

- [x] 3.1 Add `.github/workflows/ci.yml` (design D10), and a test that reads it: job `check`, the triggers, the draft
  condition, one `run` step that is the check.
- [x] 3.2 Update README.md and add CLAUDE.md (design D12, contributing spec), and a test that each states what the
  contributing spec requires.

## 4. Verification

- [x] 4.1 Run the check with infrastructure's current delivered files copied in over a scratch copy of this branch
  (`guard.py`, `quality_gates.py`): `uv run scripts/check.py` and `--delivery` pass, the `check_scope` test runs and
  passes, and complexity and size run. Record the result here.
  Result (2026-12-06, infrastructure main's `guard.py`, `guard_pytest.py`, `quality_gates.py`, `quality_audit.py`,
  `runner_capacity.py`, and website's `.github/guard-delivery.json` copied into a clone of this branch): the check
  activated the hooks, then ran 81 tests with none skipped, complexity, size and the catalogue, all passing; on the leg
  the audit ran too ("no lock file changed"). `--delivery` passed. Found on the way: `quality_gates.py` imports the
  delivered `quality_audit.py`, and without `.github/guard-delivery.json` complexity measures `guard.py` itself, so a
  partial delivery fails. A real delivery writes both.
- [x] 4.2 Check that no file on this branch is at a path the guard delivers (website's `.github/guard-delivery.json`
  list and infrastructure's `tofu/guard_delivery.tf`). Result: none of the 25 delivered paths, the mutation report's
  included, is tracked on this branch.
- [x] 4.3 Run `quality-gates.toml` through infrastructure's `quality_gates.py` config parser. Record the result.
  Result: `test_the_delivered_module_reads_it` ran in 4.1's clone and passed: `read_config` accepted it, with no
  coverage.
- [x] 4.4 `openspec validate --strict` with OpenSpec 2.0.0, the version the guard's workflow pins. Result: passed.
- [x] 4.5 Claude's review of the branch diff (by hand, since the review workflow isn't delivered yet); act on each
  finding, and repeat until a pass finds nothing new.
  Result: four passes by a separate Claude session. Pass 1 found 6 must-fixes and 11 nits, all fixed (fbcb835). The
  largest was that `check-paths.toml` skipped README.md and CLAUDE.md, which the tests read. Pass 2 found 1 must-fix
  (an overclaiming test name) and 3 nits, fixed in eea175c except one accepted: YAML keys that are equal in Python
  (`1`, `true`) are reported as repeated, harmlessly. Pass 3 found that eea175c's merge-key fix crashed on a
  self-merging anchor (fixed in 860c4db). Pass 4 found nothing new.
