# Spec Delta

## ADDED Requirements

### Requirement: A plugin's event table is well formed
When a listed plugin's directory has `contract/events.json`, it SHALL be a JSON object with no key repeated and only
the keys `version` (the number 1), `handlings`, `events` and `replies`. `handlings` SHALL map exactly `act`, `raise`,
`hold` and `ignore` to non-empty strings. Each event SHALL have only `from` (`worker` or `tooling`), `handling` (one of
the four) and a non-empty `meaning`. Each reply SHALL have only `from` (`orchestrator`) and a non-empty `meaning`.

#### Scenario: The published event table
- **WHEN** the validation runs on this repository
- **THEN** `plugins/troupe-coordination/contract/events.json` is valid

#### Scenario: An unknown handling
- **WHEN** an event's `handling` is `"later"`
- **THEN** the validation fails, naming the file, the event and the four handlings

#### Scenario: A missing meaning
- **WHEN** an event has no `meaning`
- **THEN** the validation fails, naming the file and the event's `meaning`

#### Scenario: A name used twice
- **WHEN** a name appears in both `events` and `replies`
- **THEN** the validation fails, naming it, since an event line could then be read two ways

### Requirement: Every event line a plugin's docs show names a defined message
In a plugin with an event table, every Markdown code span that starts with an issue (`#<n>`, `#12`, `<repo>#<n>` or
`infrastructure#489`) and a space SHALL continue with a placeholder in angle brackets, or with a name from the table's
`events` or `replies`, read by longest match and followed by the end of the span or `: `. Any other SHALL be reported
with its file, line and the defined names.

#### Scenario: The published skills
- **WHEN** the validation runs on this repository
- **THEN** every event line in the troupe-coordination plugin's skills and contract names a defined message

#### Scenario: An old event name
- **WHEN** a plugin's skill shows `` `#<n> needs: <command>` ``
- **THEN** the validation fails, naming the file, the line and `needs`, and listing the defined names

#### Scenario: A defined name with a detail
- **WHEN** a plugin's skill shows `` `#<n> finding: unexpected slot: go` ``
- **THEN** it's valid: the longest defined name is `finding`, followed by `: `
