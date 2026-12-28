# Proposal

## Why

`test_the_plugin_holds_exactly_its_manifest_readme_hook_and_rules`, added in #27 to catch a stray file in the
`troupe-rules` plugin, fails on the release pull request #21. On release, release-please writes
`plugins/troupe-rules/CHANGELOG.md`, and the test's list of the plugin's files doesn't allow it. #21 can't merge, so
`troupe-rules` can't be released, and troupe-run/infrastructure#684 and #26 wait on it (troupe-run/claude-plugins#33).

## What Changes

- The test allows `CHANGELOG.md` at the plugin's root, whether or not it exists, as the file release-please writes
  there. Every other file still has to be on the list, so a stray file still fails it.
- Its name says so.

The check's behaviour doesn't change, and nor do the specs: session-rules fixes only what `rules/` holds, which this
leaves alone. So the change declares `skip_specs: true`. The catalogue validation already treats a plugin's
`CHANGELOG.md` as release-please's (`scripts/catalogue.py`, `CHANGELOG`), and the other two plugins have one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. The test belongs to the check's own suite and checks the published plugin's layout; no requirement changes.

## Impact

- `scripts/tests/test_plugin_hooks.py` only.
- Once this merges, release-please's next push updates #21, and its `check` runs against a tree with the changelog.
