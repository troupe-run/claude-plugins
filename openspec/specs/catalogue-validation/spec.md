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
