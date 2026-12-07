# Spec Delta

## MODIFIED Requirements

### Requirement: The marketplace lists two plugins
`.claude-plugin/marketplace.json` SHALL list `troupe-coordination` and `troupe-decisions`, each with a `source` under
`./plugins/`, a description, and a `version` equal to its `plugin.json`'s. Each started at `0.1.0`, and only a release
moves its version.

#### Scenario: The starting versions
- **WHEN** the manifest and each `plugin.json` are read before either plugin's first release
- **THEN** both plugins are at `0.1.0` in both places

#### Scenario: After a release
- **WHEN** a release of `troupe-decisions` is merged
- **THEN** its version in its `plugin.json`, in its marketplace entry and in `.release-please-manifest.json` is the
  released one

#### Scenario: Installing by name
- **WHEN** a repository enables `troupe-coordination@troupe-run` and `troupe-decisions@troupe-run`
- **THEN** each resolves to its directory under `plugins/`, and Claude Code lists its skills
