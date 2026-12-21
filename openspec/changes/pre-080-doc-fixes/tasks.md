# Tasks

## 1. The review's tiers (#3)

- [ ] 1.1 In `openspec/config.yaml`, "Working", spell out how each tier is acted on and what the review resolves
  itself, as infrastructure's config does. Verify that `openspec instructions proposal --change pre-080-doc-fixes
  --json` shows the new line in its `context`, and that `git diff openspec/config.yaml` changes only that bullet

## 2. Pointers to the documented rules (#4)

- [ ] 2.1 `worker` skill: the `gh event listen` bullet keeps its imperative and points to pull-requests.md, "Waiting
  on GitHub", dropping the older-guard detail. Verify with `grep -n "older than" plugins/troupe-coordination/skills/worker/SKILL.md`
  (no match) and that the link is present
- [ ] 2.2 `worker` skill, "The machine is shared": drop the flake-hunt numbers and point to troupe's
  `contributing/flake-hunt.md`, keeping "never generate load yourself". Verify that `grep -n "never more than 4"` on
  the skill finds nothing and that the link is present
- [ ] 2.3 `orchestrator` skill, section 5: the bypass-merge bullet points to pull-requests.md, "Bypassing the queue".
  Verify the link is present and the bullet no longer lists the steps
- [ ] 2.4 Check every new link resolves: each target file exists on its repository's `main` (`gh api
  repos/<repo>/contents/<path>`) and holds the named heading or bold paragraph

## 3. The probe-PR exception (#11)

- [ ] 3.1 `worker` skill, "Who decides what": add the exception (a probe pull request the owner opened, once its
  results are read: `gh pr close <n>` and `git push origin --delete probe-<topic>`), linking pull-requests.md, "A probe
  pull request". Verify by reading the bullet against the doc's "How it ends"
- [ ] 3.2 `orchestrator` skill, section 2: say a worker's probe close and branch delete aren't relayed as owner
  actions. Verify by reading it next to the force-push bullet

## 4. The docstring (#12)

- [ ] 4.1 Drop the parenthetical from `scripts/openspec_pinned.py`'s docstring, matching website's copy. Verify that
  `git diff scripts/openspec_pinned.py` touches only the docstring

## 5. Verification

- [ ] 5.1 Run `uv run scripts/check.py` (with the coordinator's slot) and verify that it passes

## Workflow follow-up

- Open a draft pull request that closes #3, #4, #11 and #12 and lists what was done for each; act on Claude's review
  of the last push; archive by amending the last commit; mark it ready.
- After the merge, check each issue is closed and its card says Done.
