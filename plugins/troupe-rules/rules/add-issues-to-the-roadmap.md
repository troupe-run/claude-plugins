# Add every new troupe-run issue to the roadmap board

Every issue opened in any troupe-run repository goes onto the org's **troupe roadmap** project (project 1), when it's
created:

```bash
gh issue create -R troupe-run/<repo> --project "troupe roadmap" ...
```

If an issue was created without `--project`, add it straight away:

```bash
gh project item-add 1 --owner troupe-run --url <issue-url>
```

Then check it's there before moving on: `gh issue view <n> -R troupe-run/<repo> --json projectItems`.

**Why:** the board has no "Auto-add to project" workflow. Only manual adds and sub-issues reach it. troupe-run is on
GitHub's Free plan, which allows one auto-add workflow per project, and each one watches a single repository, so it
can't cover both troupe and infrastructure. Projects v2 workflows can't be managed in OpenTofu either. On 2026-10-14
the owner found 18 troupe issues and 21 infrastructure issues missing from the board, and chose this standing habit
over the auto-add workflow.

**How to apply:** this covers every repository in the org, including issues opened as follow-ups, flaky-test bugs and
guard fixes. Leave an issue off the board only when the owner says so for that issue.
