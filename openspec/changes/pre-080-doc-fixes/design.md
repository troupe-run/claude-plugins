# Design

## Context

See proposal.md for why. The rules this change points to are documented at these places:

- infrastructure `docs/pull-requests.md`, "Working on a pull request": **Bypassing the queue** and **Waiting on
  GitHub**; and its section "A probe pull request".
- troupe `contributing/flake-hunt.md`: the hunt's limits (`--load 2`, never more than 4; one hunt at a time; only
  with the full-check slot; never load made by hand).
- infrastructure `openspec/config.yaml`, "Working": the tiers, as worded there.

## Goals / Non-Goals

**Goals:** each skill states only what is the skill's own (who decides, which messages to send), and links the
document that holds each process rule.

**Non-Goals:** no change to the coordination contract or its event table, and none of infrastructure#518's work
(moving the orchestrator onto these skills). No change to troupe's copy of `openspec_pinned.py`.

## Decisions

- **D1. Links go to the section that holds the rule.** pull-requests.md's bold paragraphs have no anchors of their
  own, so a link goes to their section (`#working-on-a-pull-request`) and names the paragraph in words, as PR #534's
  list does. "A probe pull request" is a heading, so it links to `#a-probe-pull-request`.
- **D2. A skill keeps the one line that tells the agent to act**, and drops the detail. The worker keeps "use
  `gh event listen` rather than polling, where the guard allows it" and "never generate load yourself"; the older
  guard's commit, the poll interval and the flake-hunt numbers go to the docs. Keeping a short imperative means the
  skill still works when a reader doesn't follow the link; restating the numbers is what drifts.
- **D3. #12 matches website's wording**, which drops the example, rather than the issue's corrected example. The
  coordinator asked for website's wording, and a version example in a docstring dates as the pin moves.
- **D4. The probe exception is stated in the skill as a narrow one**, naming its two conditions (the owner opened it,
  and its results are read) and its two actions (`gh pr close`, `git push origin --delete probe-<topic>`), and links
  the doc. Everything else in the owner-only list stays as it is.

## Risks / Trade-offs

- [A linked section is renamed or moved] → the link breaks silently. Mitigation: link section headings, which change
  less often than paragraphs, and name the paragraph so a reader can find it by search.
