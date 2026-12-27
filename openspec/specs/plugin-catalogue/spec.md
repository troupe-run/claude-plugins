# plugin-catalogue Specification

## Purpose

Which plugins the `troupe-run` marketplace lists, which skills each holds, and how a troupe-run repository or workspace
enables them.

## Requirements

### Requirement: The marketplace lists three plugins
`.claude-plugin/marketplace.json` SHALL list `troupe-coordination`, `troupe-decisions` and `troupe-rules`, each with a
`source` under `./plugins/`, a description, and a `version` equal to its `plugin.json`'s. Each started at `0.1.0`, and
only a release moves its version.

#### Scenario: The starting versions
- **WHEN** the manifest and a plugin's `plugin.json` are read before that plugin's first release
- **THEN** the plugin is at `0.1.0` in both places

#### Scenario: After a release
- **WHEN** a release of `troupe-decisions` is merged
- **THEN** its version in its `plugin.json`, in its marketplace entry and in `.release-please-manifest.json` is the
  released one

#### Scenario: Installing by name
- **WHEN** a repository enables `troupe-coordination@troupe-run`, `troupe-decisions@troupe-run` and
  `troupe-rules@troupe-run`
- **THEN** each resolves to its directory under `plugins/`, and Claude Code lists its skills and hooks

### Requirement: troupe-coordination holds the worker and orchestrator skills
The `troupe-coordination` plugin SHALL hold the `worker` and `orchestrator` skills and the coordination contract, and
nothing tool-specific. Its skills SHALL be invoked as `/troupe-coordination:worker` and
`/troupe-coordination:orchestrator`.

#### Scenario: Launching a worker
- **WHEN** an orchestrator launches a worker
- **THEN** the worker's first prompt is `/troupe-coordination:worker orchestrator=<name> issue=<ref> <task>`

### Requirement: troupe-decisions holds the discuss-decision skill
The `troupe-decisions` plugin SHALL hold the `discuss-decision` skill, invoked as
`/troupe-decisions:discuss-decision`.

#### Scenario: Triage
- **WHEN** a session in troupe runs `/troupe-decisions:discuss-decision --triage`
- **THEN** the skill lists the open Decision issues and buckets them, writing nothing until the owner picks one

### Requirement: troupe-rules holds the org-wide working rules
The `troupe-rules` plugin SHALL hold the org-wide working rules and the `SessionStart` hook that puts them in context
(spec: session-rules), and no skills.

#### Scenario: What the plugin lists
- **WHEN** Claude Code loads `troupe-rules@troupe-run`
- **THEN** it registers one `SessionStart` hook and no skills, commands or agents

### Requirement: The docs say how to enable a plugin
README SHALL list each plugin, what it holds (its skills, or for `troupe-rules` its rules) and where it's enabled, and
SHALL show the project `.claude/settings.json` that enables one: `extraKnownMarketplaces` with the key `troupe-run`
pointing at `troupe-run/claude-plugins`, and `enabledPlugins`. Each plugin SHALL have a README saying what its skills
or rules do.

#### Scenario: A repository enabling troupe-coordination
- **WHEN** a contributor copies README's settings into a repository's `.claude/settings.json`
- **THEN** Claude Code offers to install the `troupe-run` marketplace and `troupe-coordination` when the folder is
  trusted

#### Scenario: Where troupe-rules is enabled
- **WHEN** a contributor reads README's plugin table
- **THEN** `troupe-rules` is listed as meant for every troupe-run repository, enabled through the
  `.claude/settings.json` that troupe-run/infrastructure delivers
