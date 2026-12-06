# Design: bootstrap-guard

## Context

See proposal.md for why, and the `quality-check`, `catalogue-validation` and `contributing` specs for what. What exists
and what this has to fit:

- `main` holds `README.md` and `LICENSE` (Apache-2.0). It's protected with `DCO` as its only required check
  (troupe-run/infrastructure#488), so every commit carries a sign-off.
- The guard runs `uv run --quiet scripts/check.py [--scope ...]` before each commit, gives up after 600 s, and passes
  `--scope` only for scopes `scripts/check-paths.toml` declares. It reads that file with `guard.check_paths(text)` and
  decides with `guard.check_scope(paths, declaration)`. `scripts/check.py` turns the hooks on through
  `guard.activate_hooks(root)` (infrastructure `scripts/guard.py`).
- Infrastructure's delivery preview writes the delivered files over a target's `main` and runs
  `uv run scripts/check.py --delivery` there. A `check.py` that refuses `--delivery` fails the preview
  (infrastructure spec: guard-delivery).
- The delivered `scripts/quality_gates.py` reads `quality-gates.toml` strictly. A missing file is an error. It needs
  `version`, `[complexity]` and `[audit]`; `[size]` is optional there but every governed repository declares it.
- website's `scripts/check.py` is the model: a list of `(label, command)` gates, each announced and timed, stopping at
  the first failure with `check: <label> failed (exit N) after T s`. website's own bootstrap was its change
  `adopt-org-workflow` (2026-10-16).
- Claude Code's documentation for marketplaces, plugins and skills (code.claude.com/docs/en/plugin-marketplaces,
  plugins/marketplace-reference, plugins-reference, skills) and the Agent Skills specification
  (agentskills.io/specification) define the formats. Claude Code ignores unknown keys; `claude plugin validate`
  reports them as warnings.
- Measured while proposing, with Claude Code 2.1.336: `claude plugin validate --strict` on a marketplace doesn't read
  the skills of the plugins it lists. On the plugin itself it passed a skill named `Bad_Name` with a misspelt
  `descripton:` key, reporting only that the description was missing. It didn't flag the name or the unknown key.

## Goals / Non-Goals

**Goals:**

- `check.py` works today, with no guard, and keeps working unchanged once the guard is delivered.
- CI has no gate of its own: every gate is in `check.py`.
- A malformed manifest or frontmatter fails the check, naming the file, the key and the fix.

**Non-Goals:**

- Validating everything Claude Code can load (hooks, MCP servers, agents, commands). The check covers what this
  repository holds and #489 plans: the catalogue, plugin manifests and skills. A change that adds another kind of
  component extends the check with it.
- Plugins from outside this repository (D5).
- Windows. CI is ubuntu-only. The check uses `pathlib` and finds tools on the PATH, so it isn't knowingly POSIX-only,
  but nothing tests it on Windows.
- Scopes. The full check is a few seconds (D9).

## Decisions

### D1. A uv script with two pinned packages

`scripts/check.py` and `scripts/catalogue.py` carry PEP 723 inline metadata: `requires-python = ">=3.14"` (as website,
owner 2026-12-02) and `dependencies = ["lizard==1.26.1", "pyyaml==6.0.3"]`. `uv run scripts/check.py` needs no
`pyproject.toml` and no lockfile. The guard runs it exactly that way.

- **PyYAML** parses frontmatter. A hand-written parser for "the YAML a skill uses" is an approximation of the format
  Claude Code reads, and it would disagree on folded and quoted scalars first.
- **lizard** is what the delivered complexity gate runs, through this interpreter, as in website.

*Why not a `pyproject.toml` with ruff and mypy, as troupe has?* The repository's content is JSON and Markdown. A Python
project would exist only to lint two scripts, and every contributor would sync it. If the Python grows, that's the
time.

### D2. The check validates; `claude plugin validate` isn't a gate

The check validates the catalogue itself, in `scripts/catalogue.py`, rather than running `claude plugin validate`:

- Measured (Context): Claude Code's validator doesn't hold a skill's name to its directory or to the Agent Skills
  format, and doesn't flag an unknown frontmatter key. Those are the mistakes most likely here.
- It would need the Claude Code CLI in CI and in every commit hook, pinned and kept up to date, for a check that
  passes what this one is for.

The rules follow the documentation (Context), not the validator's output. Where Claude Code is lenient and the
Agent Skills specification is strict (a skill's `name` is optional in Claude Code and required by the specification),
the check takes the strict rule: a skill that passes here loads in Claude Code and in other Agent Skills hosts.

### D3. Closed key sets, in one place

Claude Code ignores a key it doesn't know, so a misspelt key is silently dropped. A misspelt `disable-model-invocation`
leaves a skill invocable by the model, with nothing saying so. The check therefore treats every key it doesn't know as
an error, naming the key and the keys it takes. The known keys are module-level constants in `scripts/catalogue.py`,
one per object (`MARKETPLACE_KEYS`, `OWNER_KEYS`, `METADATA_KEYS`, `PLUGIN_ENTRY_KEYS`, `PLUGIN_MANIFEST_KEYS`,
`SKILL_KEYS`), taken from the documentation pages in Context. When Claude Code adds a field and a plugin needs it,
the change adds the key to the constant. That's a one-line change with a test, and it's reviewed like any other.

*Alternative:* warn on unknown keys and pass. Rejected: a warning in a passing commit hook is read by nobody, and an
unknown key is the most likely real mistake (repository context: a malformed input is an error, never a
fall-through).

### D4. What makes each file valid

**`.claude-plugin/marketplace.json`** must exist and be a JSON object with:

- `name`: a string in the documented format (letters, digits, `.`, `_`, `-`, starting with a letter or digit, no
  `..`), and not one of the names Claude Code reserves. The check doesn't copy the reserved list, which belongs to Claude
  Code and changes. It holds the name to `troupe-run`, the one this repository publishes (`MARKETPLACE_NAME`). A
  rename is a decision, made in this file and the constant together.
- `owner`: an object with a non-empty string `name`, and optional string `email` and `url`.
- `plugins`: an array of entries, each valid on its own (below), with no two entries sharing a name.
- optionally `$schema`, `description`, `version` (strings) and `metadata` (an object with optional string
  `description`, `version` and `pluginRoot`). The other documented top-level keys (`forceRemoveDeletedPlugins`,
  `allowCrossMarketplaceDependenciesOn`, `renames`) aren't in the set until a change needs them.

A JSON file with a key twice is refused: Python's `json` keeps the last value and says nothing, so the check reads
with `object_pairs_hook` and refuses a duplicate.

**A plugin entry** has a `name` in the documented plugin-name format and held to kebab-case
(`^[a-z0-9]+(-[a-z0-9]+)*$`), since users type it after `/plugin install`. Its `source` is a relative path (D5). It may
have `description`, `version`, `category` (strings), `tags` and `keywords` (arrays of strings), `strict` (a boolean),
and the other documented entry and manifest keys in `PLUGIN_ENTRY_KEYS`, checked for presence in the set and, where
the check reads them, for type.

**A listed plugin's directory** must exist. If it has `.claude-plugin/plugin.json`, that file must be a JSON object
whose keys are in `PLUGIN_MANIFEST_KEYS`, whose `name` is a non-empty string equal to the entry's name, and whose
`description` and `version`, when present, are strings. A plugin.json name that differs from the entry's is refused:
users install by the entry's name, and Claude Code shows the manifest's, so two names for one plugin confuse both.

**A skill's `SKILL.md`** starts with a `---` line, has a closing `---` line, and the text between parses as a YAML
mapping, with a duplicate key refused (PyYAML keeps the last one silently, so the loader is subclassed to refuse it).
Then:

- `name` (required): 1 to 64 characters, lowercase letters, digits and single hyphens, not starting or ending with a
  hyphen, and equal to the directory holding the file.
- `description` (required): a non-empty string of at most 1,024 characters.
- `description` and `when_to_use` together at most 1,536 characters, the length Claude Code's skill listing keeps.
  Text past it is cut from what the model sees, so the check refuses it instead.
- `license`: a string. `compatibility`: a string of 1 to 500 characters. `metadata`: a mapping of strings to strings.
- `allowed-tools`, `disallowed-tools`, `arguments`, `paths`: a string or a list of strings.
- `disable-model-invocation`, `user-invocable`, `background`: booleans. YAML's `yes` and `no` already load as booleans.
- `argument-hint`, `when_to_use`, `model`, `agent`: strings. `effort`: one of `low`, `medium`, `high`, `xhigh`, `max`.
  `context`: `fork`. `shell`: `bash` or `powershell`. `hooks`: a mapping.

Each problem is one line, `<path>: <key>: <what's wrong>. Fix: <what to do>`. The check reports every problem it finds
in a run, not just the first, and fails if there are any.

### D5. Plugins live in this repository

A plugin entry's `source` must be a string that starts with `./`, contains no `..` segment and no backslash, and names
a directory inside the repository. An object source (`github`, `url`, `git-subdir`, `npm`, `archive`, `command`) is
refused, saying the marketplace lists only plugins kept in this repository. `metadata.pluginRoot` with a bare source
name is refused for the same reason, since a source must start with `./`.

*Why:* a plugin from elsewhere is code this repository's check, review and guard never see, published under the
org's marketplace. Allowing one is a decision for the owner, made by changing this rule.

### D6. Which `SKILL.md` files are skills

Every file named `SKILL.md` in the repository is checked, found by walking the tree, except under `.git/` and
`openspec/`. Symbolic links are followed once and each real file is checked once: `.claude/skills/openspec-*` link to
`.agents/skills/openspec-*`, so those are checked as the `.agents` copies. The skill's directory, which `name` must
match, is the directory the file is reached through, so a link named differently from its target is refused.

That covers OpenSpec's skills, which troupe and website hold too, and every plugin's skills, wherever #489 puts them.
A `SKILL.md` that isn't meant to be a skill has no reason to be named `SKILL.md`.

### D7. The gates and their labels

| # | Label | Command | When |
|---|---|---|---|
| 1 | `check.py tests` | `python -m unittest discover -s scripts/tests` | always |
| 2 | `complexity` | `python scripts/quality_gates.py complexity [--base B]` | once `scripts/quality_gates.py` is delivered |
| 3 | `size` | `python scripts/quality_gates.py size [--base B]` | same |
| 4 | `catalogue` | `python scripts/catalogue.py` | always |
| 5 | `audit` | `python scripts/quality_gates.py audit [--base B]` | same as 2, and on CI's leg only |

`python` is the check's own interpreter (`sys.executable`), which has PyYAML and lizard. The labels are what
`check: <label> failed` prints and the guard quotes. Before the delivery, gates 2, 3 and 5 are left out and the check
prints `check: scripts/quality_gates.py isn't delivered yet, so complexity, size and audit don't run`: the file being
absent is the one state that may fall through, and it's said out loud. `--delivery` runs gate 1 alone, as website's
does: it's what infrastructure runs with a delivery written over `main`.

`QUALITY_GATES_LEG` is read as website's check reads it: unset means not the leg, `true` under GitHub Actions means the
leg, anything else is an error naming the variable. The audit has no lock file to read here (`lock_files = []`). It
runs on the leg anyway, so the day a lock file is added and listed, it's audited with no CI change.

### D8. `quality-gates.toml`

```toml
version = 1

[complexity]
block_above = 25
languages = ["python"]
exclude = ["scripts/tests/**"]

[audit]
lock_files = []
block = ["high", "critical"]

[size]
block_above = 49152
warn_above = 32768
exclude = ["openspec/changes/archive/**"]
```

The limits are website's and infrastructure's (owner, 2026-11-18 and 2026-11-19). No `[coverage]`, no `[mutation]`
(owner, 2026-12-06). It's written now, before the gates arrive, because the delivered module fails the check when the
file is missing. Until then a test parses it and checks those keys, so a typo doesn't wait for the delivery to show.
During apply it's also run once through infrastructure's current `quality_gates.py` (task 4.3).

### D9. `check-paths.toml` skips only OpenSpec

```toml
version = 1

[skip]
paths = ["openspec/**"]
```

Proposing, ticking and archiving then run no check. Nothing else is skipped: the check's tests read `README.md`,
`CLAUDE.md`, the workflow and the declarations, and the catalogue validation reads `.claude-plugin/`, every plugin's
directory and every `SKILL.md`, including under `.claude/` and `.agents/` (website skips `.claude/**`; here it holds
checked skills). Two tests hold it: one lists every file the catalogue validation reads in a fixture repository with a
skill under each skipped path, and one collects every repository path the tests read (`REPOSITORY / "..."`); each fails
if a path is under a skip entry. The delivered size gate measures every changed file, `openspec/` included, so an
OpenSpec-only commit isn't measured until CI, which ignores the declaration and runs the full check. That's the same
trade troupe and website make. The full check takes a few seconds, so there are no scopes.

### D10. CI runs the check and nothing else

`.github/workflows/ci.yml`, workflow `CI`, job `check` (the name step 2 makes a required check):

- Triggers: `pull_request` (types `opened`, `synchronize`, `reopened`, `ready_for_review`) and `merge_group`.
- The job runs for a merge group, and for a pull request that isn't a draft. A draft runs no check, as in troupe and
  website. Marking it ready (`ready_for_review`) runs it. A skipped job counts as passing for a required check, but a
  draft can't merge, so nothing lands unchecked.
- Steps: checkout (`fetch-depth: 0`, for `--base`), `astral-sh/setup-uv` pinned to the SHA the guard's workflow uses
  (`1db35dd8…`, v10.4.0), then `uv run scripts/check.py --base "$BASE"` with `QUALITY_GATES_LEG=true`. The base is the
  merge commit's first parent for a pull request, or the merge group's `base_sha`.
- `permissions: contents: read`. No secrets.

No push-to-`main` trigger (proposal, out of scope). Dependabot's `github-actions` updates for this file arrive with
step 2's delivered `.github/dependabot.yml`.

### D11. The guard is optional until it's delivered

As website's D4: `check.py` doesn't import the guard. When `scripts/guard.py` exists and the root has `.git` (a
directory, or a file in a worktree), it loads the module, calls `guard.activate_hooks(root)`, and prints a notice as
`check: <notice>`. `--delivery` doesn't, since it mustn't write git config in the preview's checkout.

A test of `check-paths.toml` through `guard.check_scope` runs only once `scripts/guard.py` exists. Until then it's
skipped with the reason "the guard isn't delivered yet", and during apply it's run once against infrastructure's
`guard.py`, with the result recorded in the task.

### D12. Contributor docs

The org's contributing guide (troupe-run/.github) already lists this repository as Apache-2.0 with DCO, and GitHub
shows it for any repository that has no CONTRIBUTING.md. So there's no CONTRIBUTING.md here, which would only repeat it.

- **README.md** keeps its first line and adds: what the repository is for, how a repository enables a plugin (once
  #489 adds one, it names them), and a **Development** section: install uv, git and the GitHub CLI, plus Node and the
  OpenSpec CLI for proposing changes, then `uv run scripts/check.py`. It links the org guide for the workflow and
  licensing.
- **CLAUDE.md**, after website's: what the repository is, the path every change follows, Conventional Commits **with**
  `git commit -s`, the check, how to respond to a guardrail, and that the guard's files and the repository's GitHub
  settings are changed in troupe-run/infrastructure. It doesn't repeat the workflow doc's rules.

### D13. Tests use the standard library

`scripts/tests/` uses `unittest` with temporary directories, and imports `check` and `catalogue` from `scripts/`. Gates
are injected, so no test runs the full check from inside itself. Each requirement's scenarios have a test named for
what it checks. The catalogue tests build fixture trees, write one fault each, and assert the exact problem line.

## Risks / Trade-offs

- [Claude Code adds a field a plugin needs, and the check refuses it] → The refusal names the key and the constant to
  add it to (D3). It's a one-line change with a test.
- [The closed sets drift from Claude Code's documentation] → They're refused on use, not silently, and the design names
  the pages they come from.
- [PyYAML parses something differently from Claude Code's parser] → Both are YAML 1.1-ish loaders; the risk is in
  exotic syntax no skill here uses. A skill that loads in one and not the other shows up when it's enabled.
- [The guard's activation or scope API changes] → The guard and `check.py` meet at `activate_hooks(root)`,
  `check_paths(text)` and `check_scope(paths, declaration)`. troupe and website call the same functions, so a change
  there breaks all three visibly.
- [This change adds a delivered path by accident] → A task checks the branch's diff against website's
  `.github/guard-delivery.json` before the pull request.

## Migration Plan

1. This branch: the change's commits, each Conventional and signed off, ending with the archive.
2. A draft pull request, "Part of troupe-run/infrastructure#494" (not `Closes`: step 2 remains). Claude's review
   (troupe-run/infrastructure's review workflow isn't delivered yet, so it's run by hand on the diff), then ready, then
   CI's `check`.
3. The owner merges. troupe-run/infrastructure#494's step 2 can then add this repository to the guard's targets.

Rollback: revert the pull request.
