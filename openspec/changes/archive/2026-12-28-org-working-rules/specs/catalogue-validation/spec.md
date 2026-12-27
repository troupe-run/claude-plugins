# Spec Delta

## ADDED Requirements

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
