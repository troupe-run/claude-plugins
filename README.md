# claude-plugins
The troupe-run org's Claude Code plugin marketplace: the agent skills used to work on troupe-run, packaged as plugins.

The marketplace is called `troupe-run`, and its catalogue is [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).

| Plugin | Holds | Enabled in |
| --- | --- | --- |
| [troupe-coordination](plugins/troupe-coordination) | `worker`, `orchestrator` | every repository (for `worker`), and the workspace folder an orchestrator runs in |
| [troupe-decisions](plugins/troupe-decisions) | `discuss-decision` | troupe |
| [troupe-rules](plugins/troupe-rules) | the org-wide working rules, and the `SessionStart` hook that puts them in context | every troupe-run repository, through the `.claude/settings.json` troupe-run/infrastructure delivers |

The skills don't name any tool. A tool-specific part, such as one for a particular terminal or workspace manager, is a
separate plugin that a person enables in their own settings. It isn't in this marketplace:
[the coordination contract](plugins/troupe-coordination/contract/README.md) says what it implements.

## Enabling a plugin

A repository, or a workspace folder, enables plugins in its project `.claude/settings.json`, through
`extraKnownMarketplaces` and `enabledPlugins`:

```json
{
  "extraKnownMarketplaces": {
    "troupe-run": {
      "source": { "source": "github", "repo": "troupe-run/claude-plugins" }
    }
  },
  "enabledPlugins": {
    "troupe-coordination@troupe-run": true
  }
}
```

Claude Code offers to install the marketplace and the enabled plugins when you trust the folder. A plugin's skills are
named after it, such as `/troupe-coordination:worker`.

## Releases

Each plugin is released on its own by [release-please](https://github.com/googleapis/release-please), the way troupe
releases its packages. Claude Code gives people a new copy of a plugin only when its version changes, so a merged change
reaches them once it's released, and not before.

- Each plugin is a component in [`release-please-config.json`](release-please-config.json), and
  [`.release-please-manifest.json`](.release-please-manifest.json) records the version it was last released at.
- On each push to `main`, the release workflow opens or updates one release pull request. That pull request moves each
  changed plugin's version in its `plugin.json`, its entry in `.claude-plugin/marketplace.json` and the manifest, and
  adds to its `CHANGELOG.md`. Merging it tags each release `<plugin>-v<version>` and publishes it.
- A commit under a plugin's directory releases that plugin when it's a `feat`, `fix`, `perf`, `revert` or `docs`, or
  marked breaking. Its Markdown is the product, so `docs` counts. Before `1.0.0`, a `feat` or breaking change moves
  the minor version, and the rest the patch. `chore`, `refactor`, `test`, `build`, `ci` and `style` release nothing
  on their own.
- Don't change a version by hand. The check refuses a version that differs between the three files.

The release pull request is opened with the `troupe-run-release` App's token, from the `release` environment, which
only `main` can use. Its commits are signed off by the App's bot. Those settings are declared in
troupe-run/infrastructure.

This repository is public. Nothing personal goes in it: no local paths, notification preferences or account details.
Those belong in a person's own settings, or in their own tooling plugin.

## Development

You need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/). It brings the Python the check runs on, and the
  check's packages.
- git and the [GitHub CLI](https://cli.github.com/).
- [Node](https://nodejs.org), which brings npx: the check runs OpenSpec through it. To propose a change you also need
  the [OpenSpec](https://github.com/Fission-AI/OpenSpec) CLI, `npm install --global @fission-ai/openspec`.

Then run the check, which is the same one CI runs and, once the guard is delivered, the one that runs before every
commit:

```sh
uv run scripts/check.py
```

It runs its own tests and validates the marketplace manifest, every plugin it lists and every skill's frontmatter
(`scripts/catalogue.py`). It also checks that a plugin's entry and its `plugin.json` both give the same `version`, that
each plugin is a release component writing both, with the version the release manifest records (see "Releases"), that a
plugin's `contract/events.json` is well formed, and that every event line the plugin's Markdown shows names an event
or reply that table defines. A failure prints `check: <gate> failed` and what to fix.

A plugin's `hooks/hooks.json` is checked too (`scripts/plugin_hooks.py`): every event, handler type and field must be
one Claude Code documents. Each `SessionStart` hook is run, and the check fails if it exits non-zero or prints more than
9,000 characters. Claude Code adds up to 10,000 characters of a hook's output to context. Over that, it saves the
output to a file and shows Claude only a 2,000-character preview, so a rule past the cut would silently stop applying.
The budget keeps a margin under that, and the check prints each hook's size and what's left. A session-start hook
the check can't run (a `prompt`, `agent`, `http` or `mcp_tool` handler, or one that runs in PowerShell) is refused.

Its last local gate, `openspec strict` (`scripts/openspec_pinned.py`), validates every spec and active change strictly
with exactly the OpenSpec version the guard pins on GitHub, `OPENSPEC_VERSION` in `.github/workflows/guard.yml`, read on
every run. It uses an `openspec` on PATH if that reports the pin, and otherwise
`npx --yes --prefer-offline @fission-ai/openspec@<pin>`. With npm's cache warm it takes under a second, and it works
offline once npm has cached the pin, in its own cache shared by every checkout on the machine. When it can't have that
version (no Node, offline before the first fetch, another version) it fails and says what to install; it never skips or
uses another version. CI's `check` job doesn't run it, and says so: the guard job runs the same validation at the same
pin.

Every change follows the path in the org's
[contributing guide](https://github.com/troupe-run/.github/blob/main/CONTRIBUTING.md): an issue, an OpenSpec change on
a branch named after it, and a pull request. Commits are
[Conventional Commits](https://www.conventionalcommits.org/) and carry a DCO sign-off: commit with `git commit -s`
(or fix a branch with `git rebase --signoff main`). Never type the `Signed-off-by:` line by hand. The rules the guard enforces are in
troupe-run/infrastructure's
[development-workflow guide](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE).
