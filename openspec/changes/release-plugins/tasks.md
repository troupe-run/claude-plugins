# Tasks

## 1. The catalogue validation's release checks

- [x] 1.1 Require a `<major>.<minor>.<patch>` `version` in each listed plugin's `plugin.json` and marketplace entry. Add
  tests for a missing entry version, a missing `plugin.json` version and a malformed one, and confirm the existing
  agree/disagree tests still pass. Verify with `uv run scripts/check.py`.
- [x] 1.2 Check `release-please-config.json` against the catalogue: one package per listed plugin, both ways; the
  `component` and `release-type`; both `extra-files`; and `signoff`. Each fault gets one line naming the file, key and
  fix. Add a test per scenario in the catalogue-validation delta, each failing first, and verify with
  `uv run scripts/check.py`.
- [x] 1.3 Check `.release-please-manifest.json`: exactly the config's packages, each at the plugin's version. Add the
  config and manifest to `inputs()`. Add tests for a hand-bumped version, an extra key and a missing key, plus one that
  writes a release pull request's files (versions moved in all three places, and a `CHANGELOG.md` added) and finds
  them valid. Verify with `uv run scripts/check.py`.
- [x] 1.4 Update README's description of what the check validates, and verify that `uv run scripts/check.py` passes,
  since the tests read README.
- [x] 1.5 Leave the plugin's `CHANGELOG.md` out of the event-line scan (design D8, from Claude's review). Add a test
  that a changelog quoting an undefined event line is valid and not an input, while a `CHANGELOG.md` deeper in the
  plugin is still scanned. The test must fail against the previous `catalogue.py`. Verify with
  `uv run scripts/check.py`.

## 2. release-please's config, manifest and workflow

- [x] 2.1 Add `release-please-config.json` (design D1, D3, D4) and `.release-please-manifest.json` at `0.1.0` for both
  plugins. Verify that `uv run scripts/catalogue.py` reports them valid.
- [x] 2.2 Run release-please 17.6.0's JSON updater with the config's own `extra-files` paths on copies of both
  files, then run `scripts/catalogue.py --root` on the copy. It must pass, with only the named entry changed. Record
  the output in the PR.
- [x] 2.3 Add `.github/workflows/release.yml` (design D5), with actions pinned to troupe's SHAs. Verify the YAML parses
  and that the environment, token permissions and action inputs match troupe's `release-please` job (`diff` against
  that job).
- [x] 2.4 Run release-please 17.6.0's own commit parsing, path split, releasable-commit filter, versioning and
  changelog notes on this branch's history and config, offline. Confirm it proposes `troupe-coordination` and
  `troupe-decisions` at `0.2.0` and includes the `docs` commits. Record the output in the PR. The planned
  `release-please release-pr --dry-run` needs a token, which the guard keeps from agents. The owner may run it as a
  further check; the PR gives the command.
- [x] 2.5 Document releasing in README: one component per plugin, which commit types release, the release pull request
  the owner merges, and the tags. Verify that `uv run scripts/check.py` passes.

## Workflow follow-up

- Open the draft PR with `Closes troupe-run/infrastructure#521`. After merge, check #521 closed and its card says
  Done, and comment there with the PR and the archived change.
- Act on Claude's review, mark ready, archive, and send ready-to-queue.
- After merge: confirm the first release pull request opens and its `check` and DCO pass.
- `autoUpdate: true` (owner, 2026-12-08) is infrastructure#540, in infrastructure.
