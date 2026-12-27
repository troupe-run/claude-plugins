# Don't remove the worktree a session is running in

A worktree can be removed only when nothing is using it: no session launched in it, no shell or process with it as
its working directory. A session that's finished its work but is still open in the worktree is still using it.

- **The session working in a worktree never removes that worktree**, or deletes its branch, even when its PR has
  merged and the work is done. It ends by saying the worktree is ready to remove and giving the path. It doesn't
  run `git worktree remove`, `rm -rf` or `git branch -D` on its own worktree, and doesn't take up a skill's offer
  to (such as `superpowers:finishing-a-development-branch`'s cleanup step).
- **The session that removes worktrees** is one launched outside them, such as the orchestrating session, launched
  in the folder that holds the repositories rather than in a worktree. Before removing one, it checks nothing is
  using it (`lsof +D <path>` lists no `claude`, shell or other process), that it has no uncommitted changes, and that
  its branch is merged (`git cherry`, and the tip matches the merged PR's head). If something is using it, leave it
  and say so.
- **Don't switch an in-use worktree to another branch** to start the next piece of work either. Ask for a new
  worktree, so each one maps to one change.

**Why:** on 2026-10-26, running several sessions at once across troupe, infrastructure and website, sessions
removed their own worktrees at the end. The removal worked, but the session's launch directory then no longer
existed, so the session was left unusable. The owner, the same day: a worktree can only be cleaned up when it's no
longer in use, not just when the session is done but still in it. Once, the orchestrating session also removed a
worktree that a finished but open session was still in (`lsof` was checked in the same command as the removal,
not before it).

**How to apply:** at the end of work in a worktree, report "ready to remove: `<path>`" and stop. When cleaning up
from outside, run the `lsof` check and read its result before removing anything.
