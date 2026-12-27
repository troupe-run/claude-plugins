# Keep issues and the roadmap board in step with the work

An issue's state and its card's Status on the **troupe roadmap** board (project 1) must match what has actually
happened. Check both at each step. Don't assume GitHub's automation did it.

- **Work starts** (the OpenSpec change's branch is created): set the card to **In Progress**.
- **The PR merges:** check that the issue is **closed**. If the PR didn't close it (no `Closes #n`, or it's in another
  repository), close it with `gh issue close <n> -R troupe-run/<repo> --comment "<PR and archived change>"`. This
  comment is the after-merge step of the workflow anyway.
- **Then:** check that the card says **Done**. If it doesn't, set it:

```bash
gh project item-edit 1 --owner troupe-run --url https://github.com/troupe-run/<repo>/issues/<n> \
  --field Status --value "Done"   # or "Todo", "In Progress"
```

Check it with `gh issue view <n> -R troupe-run/<repo> --json projectItems`, which shows each card's Status. It has no
item id (only `status` and `title`), so don't use it to look one up for `--id` (found 2026-10-18).

- **Reopen only for "wait, we forgot something"** on the same piece of work, and its card goes to **In Progress**
  (the board's "Item reopened" workflow sets it). If it's "that doesn't work, now we need to…", that's a new issue
  that says what it arose from, not a reopen (owner, 2026-10-29).
- **An issue stays open on purpose** when a merged PR only *mentions* it, or did part of the work. Examples are
  decision issues whose owner comment says they stay open, placeholders, and follow-ups. A merged PR that references
  an issue doesn't make the issue done. Close it only when the PR resolves it or the owner says so.
- **Closing the last sub-issue closes the parent** (owner, 2026-12-16). When a sub-issue closes, check its parent's
  other sub-issues (`gh api graphql` on `issue.parent.subIssues`). If every one is now closed, close the parent too,
  with a comment listing the sub-issues and their merged PRs, and set its card to **Done**. Do this for placeholders
  as well: the placeholder's sub-issues are its scope. If the parent's body names work that no sub-issue covers, file
  that work as a new sub-issue first, and close the parent only once that one is closed.

**Why:** on 2026-10-14 the owner asked for a sweep after seeing issues in an invalid state. The sweep found troupe #53,
#54 and #76 closed by merged PRs while their cards still said In Progress. No open issue had a merged PR that closed it
(the seven open issues that merged PRs mention were all correctly open). Pairs with
"Add every new troupe-run issue to the roadmap board".

**How to apply:** whenever a PR merges in any troupe-run repository, and as a quick sweep when picking up work:
compare each issue's state with its card's Status, and fix any closed issue that isn't Done, or open issue that is.
Also look for open parents whose sub-issues are all closed. On 2026-12-16, troupe #640, #641 and #126 had sat open and
In Progress after all their 0.6.0 sub-issues had closed.
