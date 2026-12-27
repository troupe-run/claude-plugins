# When the guard refuses one route, take another only if it's documented

When the guard (or a permission check) refuses an action, and a different command or API would do the same thing
and isn't refused, take that other route **only if it's documented** as allowed: in the development workflow
(`docs/development-workflow.md` in troupe-run/infrastructure), the org guide, a spec, or a standard change. If it
isn't documented, stop and ask the owner. If the owner agrees, do it, and raise an issue to document that route,
so the next session can tell from the docs.

- An undocumented route that happens to work is a gap, not permission. Using it quietly makes the refusal pointless.
- Asking is cheap. Name the refused command, the other route, and why it's needed.
- Throwaway repositories (`troupe-run/infra-probe-*`, `spike-*`) are documented as free to use however a probe
  needs, within the guard's listed exceptions (troupe-run/infrastructure#217).

**Why:** owner, 2026-10-28, during #136's probe of turning pull requests off. Recorded in
troupe-run/infrastructure#217, which documents what an agent may do in a probe repository.

**How to apply:** after any refusal, look for the documented route first. If the only way forward is undocumented,
ask before taking it, and file the documentation issue (on the board) once agreed.
