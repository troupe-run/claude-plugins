# Tasks

## 1. The plugins and the catalogue

- [x] 1.1 List `troupe-coordination` and `troupe-decisions` in `.claude-plugin/marketplace.json`, each with its
  `plugin.json`, and give the manifest a one-sentence `description`; verify that `uv run scripts/check.py`'s
  catalogue gate and `claude plugin validate --strict` on the marketplace and each plugin pass
- [x] 1.2 Put `discuss-decision` in `plugins/troupe-decisions/skills/` with only its description changed (the
  namespaced invocation); verify by diffing it against the skill it replaces
- [x] 1.3 Write README's plugin table and enabling settings, and a README for each plugin; verify that the settings
  match the plugin-catalogue spec (marketplace key `troupe-run`, repository `troupe-run/claude-plugins`)
- [x] 1.4 Give each plugin's entry a `version` equal to its `plugin.json`'s (`0.1.0`), and refuse a pair that
  disagree in `scripts/catalogue.py`, with a test for each catalogue-validation scenario; verify that the test fails
  when the check is removed, then passes

## 2. The coordination contract and skills

- [x] 2.1 Add the orchestrator's replies (`slot: go`, `slot: withdrawn`) to `contract/events.json` as `replies`, and
  make the contract README refer to them there; verify that `events.json` parses and that the README defines no
  message the table lacks
- [x] 2.2 Check the contract README against the coordination-contract spec (parse rule, handlings, overrides' closed
  schema, notification, operations, fallbacks, the checks before `remove`); verify by reading each requirement against
  the README, and record any gap fixed
- [x] 2.3 Check the worker and orchestrator skills against the coordination-contract spec, and grep that they name no
  tool and hold nothing personal; verify that `grep -rniE "orca|/Users/|~/" plugins/` finds nothing

## 3. The event table's check

- [x] 3.1 Validate any listed plugin's `contract/events.json` in `scripts/catalogue.py` (closed keys, version, the four
  handlings, each event's and reply's keys and values, no name in both), with a test per scenario in the
  catalogue-validation delta; verify that the new tests fail when their check is removed, then pass
- [x] 3.2 Scan a plugin's Markdown for event lines and match each against the table by longest name, skipping fenced
  blocks and angle-bracket placeholders, with tests for an old name, a name with a detail, a wrapped span, a link and
  a placeholder; verify that the tests fail when the scan is removed, then pass
- [x] 3.3 Return the event table and the scanned Markdown from `inputs()`, with a test; verify that the check's test of
  skipped paths still passes
- [x] 3.4 Run `uv run scripts/check.py` and verify that every gate passes, with the catalogue reporting the
  manifest and its skills valid

## 4. Integration

- [x] 4.1 Run `openspec validate skills-plugins --strict` and `claude plugin validate --strict` on the marketplace
  and each plugin, and verify that all pass

## Workflow follow-up

- Push, wait for Claude's review of the last push, and act on each finding by its tier.
- Keep the pull request a draft until troupe-run/infrastructure#494's step 2 lands, as the owner decided.
- Archive the change with `/openspec-archive-change` before the merge.
- After the merge, comment on troupe-run/infrastructure#489 with the pull request and the archived change, and check
  that its card says Done.
