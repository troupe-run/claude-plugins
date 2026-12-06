# Spec Delta

## ADDED Requirements

### Requirement: A plugin's version agrees in both places
When a plugin's marketplace entry and its `plugin.json` both give a `version`, the two SHALL be equal.

#### Scenario: Two versions for one plugin
- **WHEN** an entry says `"version": "0.1.0"` and its `plugin.json` says `"version": "0.2.0"`
- **THEN** the validation fails, naming `plugin.json`'s `version`, both values and the fix

#### Scenario: One version in both places
- **WHEN** an entry and its `plugin.json` both say `"version": "0.1.0"`
- **THEN** it's valid

### Requirement: A plugin's event table is well formed
When a listed plugin's directory has `contract/events.json`, it SHALL be a JSON object with no key repeated and only
the keys `version` (the number 1), `handlings`, `events` and `replies`. `handlings` SHALL map exactly `act`, `raise`,
`hold` and `ignore` to non-empty strings. `events` SHALL NOT be empty. Each event SHALL have only `from` (`worker` or
`tooling`), `handling` (one of the four) and a non-empty `meaning`. Each reply SHALL have only `from` (`orchestrator`)
and a non-empty `meaning`.

#### Scenario: The published event table
- **WHEN** the validation runs on this repository
- **THEN** `plugins/troupe-coordination/contract/events.json` is valid

#### Scenario: An unknown handling
- **WHEN** an event's `handling` is `"later"`
- **THEN** the validation fails, naming the file, the event and the four handlings

#### Scenario: A missing meaning
- **WHEN** an event has no `meaning`
- **THEN** the validation fails, naming the file and the event's `meaning`

#### Scenario: No events
- **WHEN** `events` is `{}`
- **THEN** the validation fails, saying `events` is empty, and every event line the plugin's docs show is reported

#### Scenario: A name used twice
- **WHEN** a name appears in both `events` and `replies`
- **THEN** the validation fails, naming it, since an event line could then be read two ways

### Requirement: Every event line a plugin's docs show names a defined message
In a plugin with an event table, every Markdown code span outside a fenced block that starts with an issue (`#<n>`,
`#12`, `<repo>#<n>`, `infrastructure#489` or `troupe-run/infrastructure#489`) and a space, and doesn't end there,
SHALL continue with a placeholder (`<`, text, `>`), or with a name from the table's `events` or `replies`, read by
longest match and followed by the end of the span or `: `. Any other SHALL be reported with its file, line and the
defined names.

#### Scenario: The published skills
- **WHEN** the validation runs on this repository
- **THEN** every event line in the troupe-coordination plugin's skills and contract names a defined message

#### Scenario: An old event name
- **WHEN** a plugin's skill shows `` `#<n> needs: <command>` ``
- **THEN** the validation fails, naming the file, the line and `needs`, and listing the defined names

#### Scenario: A defined name with a detail
- **WHEN** a plugin's skill shows `` `#<n> finding: unexpected slot: go` ``
- **THEN** it's valid: the longest defined name is `finding`, followed by `: `
