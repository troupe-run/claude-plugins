# catalogue-validation Specification

## Purpose

What makes the marketplace manifest, a listed plugin and a skill's frontmatter valid in this repository, and what the
check says when one isn't. Claude Code ignores much of what's wrong in these files; the check refuses it before it's
published.

## Requirements

### Requirement: Every problem is reported with its file, key and fix
The catalogue validation SHALL report every problem it finds in one run, one line each, naming the file, the key and
what to do, and SHALL exit non-zero when there is any. With none, it SHALL exit 0.

#### Scenario: Two faults in two files
- **WHEN** the manifest has no `owner` and a skill's `description` is empty
- **THEN** both are reported, each line naming its file and key, and the validation exits non-zero

### Requirement: The marketplace manifest is present and well formed
`.claude-plugin/marketplace.json` SHALL exist and be a JSON object with no key repeated. Its `name` SHALL be
`troupe-run`. It SHALL have an `owner` object with a non-empty string `name`, and a `plugins` array. Every key in it, in
`owner` and in `metadata` SHALL be one the check knows.

#### Scenario: No manifest
- **WHEN** `.claude-plugin/marketplace.json` doesn't exist
- **THEN** the validation fails, saying the manifest is missing and what it must declare

#### Scenario: A misspelt key
- **WHEN** the manifest has `"plugin": []` instead of `"plugins": []`
- **THEN** the validation reports `plugin` as unknown, listing the keys the manifest takes, and reports `plugins` as
  missing

#### Scenario: A repeated key
- **WHEN** the manifest names `name` twice
- **THEN** the validation fails, naming the repeated key, rather than keeping one of the values

#### Scenario: The published manifest with no plugins
- **WHEN** the manifest is `{"name": "troupe-run", "owner": {"name": "troupe-run"}, "plugins": []}`
- **THEN** it's valid

### Requirement: Each listed plugin is kept in this repository
Each entry in `plugins` SHALL have a kebab-case `name` that no other entry has, and a `source` that is a string
starting with `./`, with no `..` segment and no backslash, naming a directory in this repository other than its root. Every key in the entry
SHALL be one the check knows. When the plugin's directory has `.claude-plugin/plugin.json`, that file SHALL be a JSON
object with only known keys, and its `name` SHALL equal the entry's.

#### Scenario: A plugin from elsewhere
- **WHEN** an entry's `source` is `{"source": "github", "repo": "someone/plugin"}`
- **THEN** the validation fails, saying the marketplace lists only plugins kept in this repository

#### Scenario: A source that leaves the repository
- **WHEN** an entry's `source` is `./plugins/../../elsewhere`
- **THEN** the validation fails, naming the `..` segment

#### Scenario: A missing plugin directory
- **WHEN** an entry's `source` is `./plugins/absent` and that directory doesn't exist
- **THEN** the validation fails, naming the entry and the path

#### Scenario: Two names for one plugin
- **WHEN** an entry is named `troupe-decisions` and its `plugin.json` says `"name": "decisions"`
- **THEN** the validation fails, naming both

#### Scenario: Two entries with one name
- **WHEN** two entries are both named `troupe-decisions`
- **THEN** the validation fails, naming the duplicate

### Requirement: Every skill has YAML frontmatter
Every `SKILL.md` in the repository, outside `.git/` and `openspec/`, SHALL start with YAML frontmatter between `---`
lines that parses as a mapping with no key repeated. A file reached through a symbolic link SHALL be checked once,
under the directory it's reached through.

#### Scenario: OpenSpec's generated skills
- **WHEN** the validation runs on this repository's `.agents/skills/openspec-*/SKILL.md`, linked from
  `.claude/skills/`
- **THEN** each is valid and is checked once

#### Scenario: No frontmatter
- **WHEN** a `SKILL.md` doesn't start with a `---` line
- **THEN** the validation fails, saying the file needs frontmatter with `name` and `description`

### Requirement: A skill's name is its directory's
A skill's `name` SHALL be 1 to 64 lowercase letters, digits and single hyphens, not starting or ending with a hyphen,
and SHALL equal the name of the directory the file is in.

#### Scenario: A name that doesn't match its directory
- **WHEN** `skills/discuss-decision/SKILL.md` says `name: discuss`
- **THEN** the validation fails, naming the file, the name and the directory

#### Scenario: A name in the wrong format
- **WHEN** a skill's `name` is `Bad_Name`
- **THEN** the validation fails, saying what a name may contain

### Requirement: A skill's description fits the listing
A skill's `description` SHALL be a non-empty string of at most 1,024 characters, and `description` and `when_to_use`
together SHALL be at most 1,536 characters, the length Claude Code's skill listing keeps.

#### Scenario: A description the listing would cut
- **WHEN** a skill's `description` and `when_to_use` together are 1,600 characters
- **THEN** the validation fails, giving the length and the limit

### Requirement: A skill's keys are known and typed
Every key in a skill's frontmatter SHALL be one the check knows, with a value of the type that key takes.

#### Scenario: A misspelt key
- **WHEN** a skill's frontmatter has `disable-model-invokation: true`
- **THEN** the validation reports the key as unknown, listing the keys a skill takes

#### Scenario: A value of the wrong type
- **WHEN** a skill's `user-invocable` is `"false"` in quotes
- **THEN** the validation fails, saying `user-invocable` takes a boolean

### Requirement: A plugin's version agrees in both places
A listed plugin SHALL have a `plugin.json`, and it and the plugin's marketplace entry SHALL both give a `version`, as
`<major>.<minor>.<patch>`, and the two SHALL be equal. Release-please writes the version into both files and skips a file that has none, so a missing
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

#### Scenario: No plugin.json
- **WHEN** a listed plugin's directory has no `.claude-plugin/plugin.json`
- **THEN** the validation fails, naming the file and saying to add it with the plugin's name and version

#### Scenario: A version that isn't one
- **WHEN** a plugin's `plugin.json` says `"version": "latest"`
- **THEN** the validation fails, naming `version` and the form a version takes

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

### Requirement: Every listed plugin is a release component
Once a plugin is listed, `release-please-config.json` SHALL be a JSON object whose `packages` has one package per
listed plugin, keyed by its directory without `./`, and no other. Each package SHALL have `component` equal to the
plugin's name and `release-type` `simple`, and its `extra-files` SHALL write `$.version` in `.claude-plugin/plugin.json`
and the plugin's entry's version in `/.claude-plugin/marketplace.json`.

#### Scenario: The published config
- **WHEN** the validation runs on this repository
- **THEN** both plugins are components, each writing both version files, and the config is valid

#### Scenario: No plugins and no release files
- **WHEN** the manifest lists no plugins and neither release file exists
- **THEN** it's valid

#### Scenario: A plugin with no component
- **WHEN** the manifest lists a plugin whose directory isn't a package in `release-please-config.json`
- **THEN** the validation fails, naming the plugin and saying to add its package

#### Scenario: A component with no plugin
- **WHEN** `release-please-config.json` has a package for a directory no listed plugin uses
- **THEN** the validation fails, naming the package and saying to remove it or list its plugin

#### Scenario: A component that doesn't write the marketplace
- **WHEN** a plugin's package has no extra file for its entry in `.claude-plugin/marketplace.json`
- **THEN** the validation fails, naming the package's `extra-files` and the entry it must write

### Requirement: Release pull requests are signed off
`release-please-config.json` SHALL set a non-empty `signoff`, the release App's bot that signs the release pull request's commits.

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

### Requirement: A plugin's release changelog isn't scanned for event lines
The event-line check SHALL NOT read the `CHANGELOG.md` that release-please writes in a plugin's directory. Any other
Markdown file in the plugin, including a `CHANGELOG.md` deeper in it, SHALL still be read.

#### Scenario: An event line in the release changelog
- **WHEN** a plugin with an event table has a `CHANGELOG.md` listing a commit whose subject quotes `` `#12 needs: x` ``
- **THEN** it's valid: the changelog is history written from commit subjects, not a message the skills send

#### Scenario: A changelog deeper in the plugin
- **WHEN** `skills/w/CHANGELOG.md` in that plugin shows `` `#12 needs: x` ``
- **THEN** the validation fails, naming that file and line

### Requirement: A listed plugin's hooks file is well formed
When a listed plugin's directory has `hooks/hooks.json`, it SHALL be a JSON object with no key repeated, holding only
`description` and `hooks`. `hooks` SHALL map event names the check knows to non-empty arrays of groups. Each group
SHALL hold an optional string `matcher` and a non-empty `hooks` array of handlers, each with a `type` the check knows
and, for `command`, a non-empty string `command`.

#### Scenario: A misspelt event
- **WHEN** a plugin's `hooks/hooks.json` registers `"SessionStarts"`
- **THEN** the validation fails, naming the file and the key and listing the events the check knows

#### Scenario: A command handler with no command
- **WHEN** a handler is `{"type": "command"}`
- **THEN** the validation fails, naming the handler's place in the file and saying to give it a `command`

#### Scenario: A plugin with no hooks
- **WHEN** a listed plugin has no `hooks/hooks.json`
- **THEN** the validation reports nothing about hooks for it

### Requirement: Session-start hook output stays inside the budget
The check SHALL run every `SessionStart` command hook of every listed plugin, from the repository root with
`CLAUDE_PLUGIN_ROOT` set to the plugin's directory, and SHALL fail when one exits non-zero or prints more than 9,000
characters. It SHALL print each hook's size and the characters left under 9,000.

#### Scenario: Under the budget
- **WHEN** `troupe-rules`' hook prints 7,700 characters
- **THEN** the check passes and prints the hook, `7700` characters and `1300` left

#### Scenario: Over the budget
- **WHEN** a `SessionStart` hook prints 9,001 characters
- **THEN** the validation fails, naming the plugin, the hook, its size and the 9,000 budget, and saying to shorten what
  it prints

#### Scenario: A hook that fails
- **WHEN** a `SessionStart` hook exits non-zero
- **THEN** the validation fails, naming the plugin, the hook and its exit code

### Requirement: A session-start hook the check can't measure is refused
A `SessionStart` handler whose `type` isn't `command`, or that sets `"shell": "powershell"`, SHALL be refused,
because the check can't run it to measure what it adds to context.

#### Scenario: A prompt handler at session start
- **WHEN** a plugin registers a `SessionStart` handler of type `prompt`
- **THEN** the validation fails, naming the handler and saying session-start hooks here are `command` hooks, so their
  output can be measured

#### Scenario: A PowerShell hook at session start
- **WHEN** a plugin's `SessionStart` command handler sets `"shell": "powershell"`
- **THEN** the validation fails, naming the handler and saying to run it in the default shell
