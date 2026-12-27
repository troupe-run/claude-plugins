# session-rules Specification

## Purpose

The org-wide working rules every troupe-run session has in context: where their text lives, how the `troupe-rules`
plugin puts them in context at every session start, including after `/clear` and compaction, and the budget that keeps
them inside Claude Code's cap on hook output.

## Requirements

### Requirement: The rules' text lives once, in the troupe-rules plugin
The `troupe-rules` plugin SHALL hold each org-wide working rule as one Markdown file under
`plugins/troupe-rules/rules/`. That file SHALL be the only copy of the rule's text in troupe-run's repositories. No
repository SHALL copy it into its own `CLAUDE.md` or rules.

#### Scenario: The four rules
- **WHEN** `plugins/troupe-rules/rules/` is listed
- **THEN** it holds `add-issues-to-the-roadmap.md`, `keep-issues-and-the-board-in-sync.md`,
  `dont-remove-the-worktree-youre-in.md` and `guard-refusal-other-routes.md`, and nothing else

#### Scenario: Changing a rule
- **WHEN** a rule's wording changes
- **THEN** only its file under `plugins/troupe-rules/rules/` changes, and sessions get the new text once the plugin's
  next release is installed

### Requirement: The rules hold nothing personal and stand alone
Each rule file SHALL hold no local path, machine name or account detail, and SHALL NOT link to another rule by file,
since the rules reach Claude as one block of text. A rule that refers to another SHALL name it by its title.

#### Scenario: The orchestrating session
- **WHEN** the worktree rule says which session removes worktrees
- **THEN** it says "the orchestrating session, launched in the folder that holds the repositories rather than in a
  worktree", with no path

#### Scenario: The board rules pair up
- **WHEN** the board rule refers to the rule about adding issues to the board
- **THEN** it names "Add every new troupe-run issue to the roadmap board", with no link to a `.md` file

### Requirement: Every session start puts the rules in context
The `troupe-rules` plugin SHALL register a `SessionStart` hook with no matcher, so it runs on `startup`, `resume`,
`clear`, `compact` and `fork`. The hook SHALL print the rule files, in file-name order, and nothing else, and SHALL
exit 0.

#### Scenario: A new session
- **WHEN** a session starts in a repository that enables `troupe-rules@troupe-run`
- **THEN** the four rules are in its context, without any repository holding a copy of them

#### Scenario: After /clear
- **WHEN** the user runs `/clear` in that session
- **THEN** the hook runs again with source `clear`, and the rules are in the cleared session's context

#### Scenario: After compaction
- **WHEN** the session is compacted, by `/compact` or automatically
- **THEN** the hook runs again with source `compact`, and the rules are in the compacted session's context

### Requirement: The hook only reads its own plugin
The `troupe-rules` hook SHALL read only files inside its plugin directory, and SHALL create, change and delete no
file anywhere. The plugin SHALL NOT look for, migrate or remove copies of the rules kept outside this repository.

#### Scenario: A session start leaves the machine as it was
- **WHEN** the hook runs
- **THEN** no file is created, changed or removed, in the plugin directory or in the user's home directory

#### Scenario: A copy of the rules in a user's own settings
- **WHEN** a user also keeps a copy of the rules in their own Claude Code settings
- **THEN** the plugin leaves it alone, and the user retires it by hand

### Requirement: The rules stay inside the hook output budget
The `troupe-rules` hook's output SHALL be at most 9,000 characters, a 1,000-character margin below the 10,000 at which
Claude Code stops adding hook output to context and shows a 2,000-character preview instead.

#### Scenario: A rule that would push it over
- **WHEN** a change grows the rules so the hook prints 9,001 characters
- **THEN** `uv run scripts/check.py` fails, naming the hook and its size, and the change can't merge
