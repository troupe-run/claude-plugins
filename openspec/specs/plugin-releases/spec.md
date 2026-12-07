# plugin-releases Specification

## Purpose

How each plugin the `troupe-run` marketplace lists is versioned and released, so that a merged change reaches the
people who use the plugin once it's released, and an unreleased change doesn't.

## Requirements

### Requirement: Each plugin is its own release component
release-please SHALL release each listed plugin as its own component, named after the plugin, from the plugin's
directory. Each component SHALL have its own version, its own `CHANGELOG.md` in that directory, and tags of the form
`<plugin>-v<version>`.

#### Scenario: A change to one plugin
- **WHEN** a `fix` commit that touches only `plugins/troupe-decisions/` lands on `main`
- **THEN** the release pull request moves `troupe-decisions` to its next patch version and leaves
  `troupe-coordination` where it is

#### Scenario: A release is merged
- **WHEN** the release pull request that moves `troupe-decisions` to `0.2.1` is merged
- **THEN** the tag `troupe-decisions-v0.2.1` and its GitHub release are created, with the notes from
  `plugins/troupe-decisions/CHANGELOG.md`

### Requirement: A release writes the version everywhere Claude Code reads it
A release SHALL write the component's new version into the plugin's `.claude-plugin/plugin.json` and into that
plugin's entry in `.claude-plugin/marketplace.json`, in the same commit, and SHALL change no other entry.

#### Scenario: Releasing one plugin
- **WHEN** the release pull request moves `troupe-coordination` from `0.2.0` to `0.3.0`
- **THEN** its `plugin.json` and its marketplace entry both say `0.3.0`, and `troupe-decisions`'s entry is unchanged

### Requirement: Which commits release a plugin
A commit under a plugin's directory SHALL release that plugin when its type is `feat`, `fix`, `perf`, `revert` or
`docs`, or when it's marked breaking. Any other type SHALL NOT release it on its own. Before `1.0.0`, a breaking change
or a `feat` SHALL move the minor version, and any other releasing commit the patch version.

#### Scenario: A skill's text changes
- **WHEN** a `docs` commit changes `plugins/troupe-coordination/skills/worker/SKILL.md`
- **THEN** the release pull request moves `troupe-coordination` to its next patch version, and lists the commit under
  "Documentation"

#### Scenario: Only a chore
- **WHEN** the only commit under a plugin's directory since its last release is a `chore`
- **THEN** no release of that plugin is proposed

### Requirement: Release pull requests are opened by the release App and signed off
The release workflow SHALL run on each push to `main`. It SHALL open or update the release pull request, and tag and
release a merged one, with a token minted for the `troupe-run-release` App in the `release` environment. Every commit
the release pull request carries SHALL have a DCO sign-off by the App's bot.

#### Scenario: CI runs on the release pull request
- **WHEN** the release workflow opens a release pull request
- **THEN** the pull request's workflows run, because a token other than `GITHUB_TOKEN` opened it, and the DCO check
  passes on its commit

#### Scenario: Another branch's workflow
- **WHEN** a workflow runs from any branch other than `main`
- **THEN** it can't use the `release` environment, so it can't read the App's key
