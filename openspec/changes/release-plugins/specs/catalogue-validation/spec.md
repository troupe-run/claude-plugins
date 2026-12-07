# Spec Delta

## MODIFIED Requirements

### Requirement: A plugin's version agrees in both places
A listed plugin's marketplace entry and its `plugin.json` SHALL both give a `version`, as `<major>.<minor>.<patch>`, and
the two SHALL be equal. Release-please writes the version into both files and skips a file that has none, so a missing
version is an error rather than something it fills in later.

#### Scenario: Two versions for one plugin
- **WHEN** an entry says `"version": "0.1.0"` and its `plugin.json` says `"version": "0.2.0"`
- **THEN** the validation fails, naming `plugin.json`'s `version`, both values and the fix

#### Scenario: One version in both places
- **WHEN** an entry and its `plugin.json` both say `"version": "0.1.0"`
- **THEN** it's valid

#### Scenario: No version in the entry
- **WHEN** a plugin's `plugin.json` says `"version": "0.1.0"` and its marketplace entry gives none
- **THEN** the validation fails, naming the entry's `version` and saying to add the plugin's version

#### Scenario: A version that isn't one
- **WHEN** a plugin's `plugin.json` says `"version": "latest"`
- **THEN** the validation fails, naming `version` and the form a version takes

## ADDED Requirements

### Requirement: Every listed plugin is a release component
`release-please-config.json` SHALL be a JSON object whose `packages` has exactly one package per listed plugin, keyed by
the plugin's directory without `./`, and no other. Each package SHALL have `component` equal to the plugin's name and
`release-type` `simple`. Its `extra-files` SHALL write `$.version` in `.claude-plugin/plugin.json` and the plugin's
entry's version in `/.claude-plugin/marketplace.json`. The config SHALL set `signoff`.

#### Scenario: The published config
- **WHEN** the validation runs on this repository
- **THEN** both plugins are components, each writing both version files, and the config is valid

#### Scenario: A plugin with no component
- **WHEN** the manifest lists a plugin whose directory isn't a package in `release-please-config.json`
- **THEN** the validation fails, naming the plugin and saying to add its package

#### Scenario: A component with no plugin
- **WHEN** `release-please-config.json` has a package for a directory no listed plugin uses
- **THEN** the validation fails, naming the package and saying to remove it or list its plugin

#### Scenario: A component that doesn't write the marketplace
- **WHEN** a plugin's package has no extra file for its entry in `.claude-plugin/marketplace.json`
- **THEN** the validation fails, naming the package's `extra-files` and the entry it must write

#### Scenario: No sign-off
- **WHEN** `release-please-config.json` has no `signoff`
- **THEN** the validation fails, saying release pull requests must be signed off because `main` requires DCO

### Requirement: The release manifest records each plugin's version
`.release-please-manifest.json` SHALL be a JSON object with exactly one key per package in `release-please-config.json`,
and each value SHALL equal the version that plugin's `plugin.json` and marketplace entry give.

#### Scenario: A version bumped by hand
- **WHEN** a plugin's `plugin.json` and entry say `0.3.0` and the manifest says `0.2.0`
- **THEN** the validation fails, naming the manifest's key, both versions and saying release-please moves versions

#### Scenario: A release pull request's files
- **WHEN** release-please has moved a plugin to `0.3.0` in its `plugin.json`, its entry and the manifest, and added a
  `CHANGELOG.md` in its directory
- **THEN** it's valid
