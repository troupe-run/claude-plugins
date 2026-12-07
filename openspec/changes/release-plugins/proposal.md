# Proposal: release the plugins with release-please

## Why

Claude Code gives a person a new copy of an installed plugin only when its version changes. Both plugins have said
`0.1.0` since they landed, and their skills have changed since. Anyone who installed one early still has the old text
under the same version, and nothing tells them. troupe-run/infrastructure#521 says each plugin is versioned and
released the way troupe's packages are, so that a merged change reaches the people who use it once it's released, and
an unreleased one doesn't (owner, 2026-12-06).

Step 1 is in place. infrastructure#529 gave this repository a `release` environment that only `main` can use,
`RELEASE_APP_CLIENT_ID`, a ruleset that lets only the release App write `release-please--*` branches, and
release-please's labels. The guard exempts those branches. The owner has set `RELEASE_APP_PRIVATE_KEY` and installed the
App here. This change is step 2, the part in this repository.

## What Changes

- **release-please's config and manifest** (`release-please-config.json`, `.release-please-manifest.json`), with one
  component per plugin: `troupe-coordination` and `troupe-decisions`. Each component:
  - has its own CHANGELOG in its plugin directory;
  - writes its version into its `plugin.json` and into its entry in `.claude-plugin/marketplace.json`;
  - is tagged `<plugin>-v<version>`.
- **Release PR commits are signed off by the release App's bot.** `main` requires DCO.
- **A change to a skill's text releases its plugin.** In a plugin, the Markdown is the product, so a `docs` commit
  under a plugin's directory counts like a `fix`. troupe hides `docs`, and this differs from troupe on purpose.
- **The release workflow** (`.github/workflows/release.yml`) runs on each push to `main`. It mints the release App's
  token in the `release` environment, then opens or updates the release pull request, or tags and releases a merged
  one.
- **The catalogue validation checks the release setup.**
  - Every listed plugin is a component, and no other component exists.
  - Each component writes both version files.
  - The manifest's version equals the plugin's `plugin.json` and marketplace entry.
  - Every plugin gives a version in both places.
  - It accepts what release-please writes: a version bumped in both files, and a CHANGELOG in the plugin's directory.
- **Docs.** README says how plugins are released and which commits release one.

Out of scope:

- Whether the marketplace sets `autoUpdate`. The key goes on `marketplace` in troupe-run/infrastructure's
  `tofu/claude-plugins.json` (infrastructure#531), not here, and it waits on the owner's decision.
- The infrastructure side (environment, ruleset, labels, the guard's exemption, protected paths for auto-merge). That's
  infrastructure#529, merged.
- troupe's after-release checks (release tags, release notes) and its bundle and pinning jobs. See design.md.

## Capabilities

### New Capabilities

- `plugin-releases`: how a plugin is versioned and released. It covers one component per plugin, which commits release
  one, the release pull request and its sign-off, the tags and changelogs, and the credentials the workflow uses.

### Modified Capabilities

- `catalogue-validation`: a plugin's version is now required in both its `plugin.json` and its entry. A new requirement
  checks release-please's config and manifest against the catalogue.
- `plugin-catalogue`: the plugins start at `0.1.0`, then release-please moves their versions. Before this change, the
  starting versions were a fixed fact.

## Impact

- New files: `release-please-config.json`, `.release-please-manifest.json`, `.github/workflows/release.yml`.
- `scripts/catalogue.py` and `scripts/tests/test_catalogue.py`: the release checks, and the config and manifest as
  inputs the validation reads.
- README's contributor section.
- After merge, the first run opens a release pull request. Both plugins go to `0.2.0` from all their history since
  `0.1.0`, which was never tagged.
- Dependencies: two pinned GitHub Actions, `actions/create-github-app-token` and
  `googleapis/release-please-action`, the same versions troupe pins.
