# Design: release the plugins with release-please

## Context

See proposal.md for why. What exists:

- Each plugin gives `"version": "0.1.0"` in `plugins/<name>/.claude-plugin/plugin.json` and in its entry in
  `.claude-plugin/marketplace.json`. The catalogue validation refuses the two when both are present and differ (the
  skills-plugins change, design D11). It doesn't require either one.
- troupe's release setup is the model:
  - `release-please-config.json`, `.release-please-manifest.json` and `.github/workflows/release.yml`;
  - release-please 17.6.0 through `googleapis/release-please-action` v5.0.0;
  - a token from `actions/create-github-app-token` v3.4.0 in the `release` environment;
  - `signoff` set to the App's bot.
- infrastructure#529 gave this repository the same `release` environment, client-ID variable, "release branches"
  ruleset and labels. The guard exempts `release-please--*` branches here. Auto-merge already treats the config and
  manifest as protected paths.
- CI's `check` runs on every pull request that isn't a draft. release-please opens its pull requests ready, not as
  drafts.

## Goals / Non-Goals

**Goals:**

- A merged change to a plugin reaches its users through a release pull request the owner merges, with nothing written
  by hand.
- The catalogue validation refuses a setup in which release-please would quietly skip a plugin or a file.

**Non-Goals:**

- Carrying over troupe's other release jobs:
  - `bundle-gate` and `pin-bundle`: there's no bundle here.
  - `notify-website`: no docs site is built from this repository.
  - `release-tags` and `release-notes`: troupe-specific scripts for faults seen with 17 components (#484, #486). See
    Risks.
- `autoUpdate` on the marketplace. The owner decided `true` (2026-12-08), done in infrastructure#540.
- A closed schema for release-please's config. release-please publishes its own schema, and the config names it in
  `$schema`. The validation checks only what ties the config to the catalogue (D7).

## Decisions

**D1. Release type `simple`, with both version files as JSON extra files.** Each package is
`plugins/<name>`, with `release-type: simple` and `component: <name>`. `simple` writes the CHANGELOG and a
`version.txt`, but only if the `version.txt` already exists (`createIfMissing: false`), so no stray file appears. The
two version files are `extra-files` of type `json`:

- `.claude-plugin/plugin.json` at `$.version`, a path relative to the package;
- `/.claude-plugin/marketplace.json` at `$.plugins[?(@.name=='<name>')].version`, from the repository root.

Alternatives considered:

- `node`: it wants a `package.json`.
- `version-file`: `simple`'s `DefaultUpdater` would replace the whole file with the version.

Verified by running release-please 17.6.0's `GenericJson` updater on copies of both files. Only the named entry's
`version` changed, the formatting was kept, and the catalogue validation passed on the result.

**D2. The manifest starts at `0.1.0`, with no tag.** When the manifest gives a version that has no release,
release-please treats that version as the last release and reads every commit under the package (up to
`commit-search-depth`). So the first release pull request moves both plugins from `0.1.0` to `0.2.0`: each has a
`feat` in its history. That's what's wanted: a person who installed `0.1.0` early has older text under the same
version, and only a new version gives them the current text.

Alternatives considered:

- `bootstrap-sha` at this change's merge: no release until a plugin changes again, so those early copies stay stale.
- A manifest at `0.0.0`: the manifest would disagree with `plugin.json`, which the validation refuses.

**D3. `docs` releases a plugin.** A plugin's skills and contract are Markdown, and most changes to them so far have
been `docs` commits (`git log -- plugins`). So `changelog-sections` shows `docs` as "Documentation" instead of hiding
it. release-please releases only for commit types that aren't hidden, so a `docs` commit under a plugin's directory
releases a patch. Other types stay hidden: `chore`, `style`, `refactor`, `test`, `build`, `ci`, `deps`. Commits are
split by path, so a `docs` commit to README.md or `openspec/` releases nothing. This is the one way the config differs
from troupe's.

Alternative considered: require `feat` or `fix` for every skill edit. Nothing enforces it, and a skill change committed
as `docs` would never reach anyone.

**D4. The rest of the config is troupe's:**

- `bump-minor-pre-major`, so a breaking change moves `0.x` to `0.(x+1)`;
- `prerelease` (GitHub marks `0.x` releases as pre-releases);
- `include-component-in-tag`, giving tags like `troupe-coordination-v0.2.0`;
- `commit-batch-size` and `commit-search-depth`;
- `signoff`, with the same App bot (`troupe-run-release[bot]`, user ID 341990208), because `main` requires DCO and
  the merge queue keeps the commit's trailers.

One release pull request carries both components. That's release-please's default, the same as troupe.

**D5. The workflow is troupe's `release-please` job alone.** It has:

- `on: push` to `main`;
- `permissions: contents: read`;
- a `release` concurrency group that cancels nothing;
- `environment: release`, so only `main` can read the key;
- a token minted with only `contents`, `pull-requests` and `issues` write;
- the release-please action with this repository's config and manifest.

Actions are pinned by full SHA, at the versions troupe pins.

**D6. Where the checks live.** The release checks go in `scripts/catalogue.py`, next to the version check they extend,
so they run in the same gate (`catalogue`) locally, in the commit hook and in CI. `inputs()` adds the config and
manifest, so the test that no skipped path is an input covers them.

**D7. What the validation checks in the config, and what it leaves to release-please.**

Checked, because each one, if wrong, makes release-please skip a plugin or a file without failing:

- that `packages` and the listed plugins agree, both ways;
- `component`;
- `release-type`;
- the two `extra-files`;
- `signoff`;
- that the manifest's keys and versions agree.

Not checked: release-please's other keys. Its own schema covers them, and a typo there changes the changelog, not
which plugins get released.

A missing version in `plugin.json` or the entry is now an error. release-please's JSON updater logs "No string in …
Skipping" and carries on.

**D8. The release changelog isn't scanned for event lines.** In a plugin with an event table, the validation checks
every event line its Markdown shows. release-please writes `CHANGELOG.md` in the plugin's directory from commit
subjects, so a `docs` subject quoting an old event name would fail `check` on the release pull request and need a
hand edit. That file alone is left out; a `CHANGELOG.md` deeper in the plugin is still scanned. Found by Claude's
review of #6.

## Risks / Trade-offs

- [A release skips a component or garbles its notes, and the run passes (troupe #484, #486)] → With two components and
  short release bodies, the causes are much less likely than in troupe (one with 17 components, the other an
  overflowing body). The release pull request and the tags are visible after each merge. Porting troupe's
  `release_tags.py` and `release_notes.py` is claude-plugins#5 (owner, 2026-12-08).
- [The first release pull request's changelog lists all history since the plugins landed] → That's what D2 intends.
  The owner reviews it before merging.
- [A `docs` commit that only fixes a typo in a plugin's README still releases a patch] → Cheap. The README is shipped
  in the plugin, so its users see the fix.
- [The marketplace entry's filter doesn't match after a plugin is renamed] → The validation requires the extra file's
  filter to name the entry's plugin (D7), so a rename that misses it fails the check.

## Migration Plan

1. Merge this change. The first push to `main` runs the workflow, which opens "chore: release main" moving both
   plugins to `0.2.0`.
2. CI's `check` and DCO run on it. The owner reviews and merges it. The next run tags `troupe-coordination-v0.2.0` and
   `troupe-decisions-v0.2.0` and creates their releases.
3. Rollback: revert the workflow. Tags and releases already made stay, and do no harm.

Nothing more is needed in troupe-run/infrastructure for this change. `autoUpdate: true` (owner, 2026-12-08) is
infrastructure#540, a follow-up there.
