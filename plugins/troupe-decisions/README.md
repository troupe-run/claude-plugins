# troupe-decisions

**`discuss-decision`** works through one troupe-run Decision issue with the owner, from context to a recorded, closed
outcome, or triages all open Decision issues. It reads the issue, its links and the repository's OpenSpec specs,
frames the options, discusses them one question at a time, and drafts the closing or progress comment for the owner
to approve before posting anything.

troupe enables this plugin in its `.claude/settings.json`.

To install it for yourself rather than through a repository's settings:

```sh
claude plugin install troupe-decisions --marketplace troupe-run/claude-plugins
```
