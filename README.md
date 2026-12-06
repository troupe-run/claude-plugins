# claude-plugins
The troupe-run org's Claude Code plugin marketplace: the agent skills used to work on troupe-run, packaged as plugins.

The marketplace is called `troupe-run`, and its catalogue is [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).

| Plugin | Skills | Enabled in |
| --- | --- | --- |
| [troupe-coordination](plugins/troupe-coordination) | `worker`, `orchestrator` | every repository (for `worker`), and the workspace folder an orchestrator runs in |
| [troupe-decisions](plugins/troupe-decisions) | `discuss-decision` | troupe |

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

This repository is public. Nothing personal goes in it: no local paths, notification preferences or account details.
Those belong in a person's own settings, or in their own tooling plugin.

## Development

You need:

- [uv](https://docs.astral.sh/uv/getting-started/installation/). It brings the Python the check runs on, and the
  check's packages.
- git and the [GitHub CLI](https://cli.github.com/).
- To propose a change: [Node](https://nodejs.org) and the [OpenSpec](https://github.com/Fission-AI/OpenSpec) CLI,
  `npm install --global @fission-ai/openspec`.

Then run the check, which is the same one CI runs and, once the guard is delivered, the one that runs before every
commit:

```sh
uv run scripts/check.py
```

It runs its own tests and validates the marketplace manifest, every plugin it lists and every skill's frontmatter
(`scripts/catalogue.py`). It also checks that a plugin's entry and its `plugin.json` give the same `version`, that a
plugin's `contract/events.json` is well formed, and that every event line the plugin's Markdown shows names an event
or reply that table defines. A failure prints `check: <gate> failed` and what to fix.

Every change follows the path in the org's
[contributing guide](https://github.com/troupe-run/.github/blob/main/CONTRIBUTING.md): an issue, an OpenSpec change on
a branch named after it, and a pull request. Commits are
[Conventional Commits](https://www.conventionalcommits.org/) and carry a DCO sign-off: commit with `git commit -s`
(or fix a branch with `git rebase --signoff main`). Never type the `Signed-off-by:` line by hand. The rules the guard enforces are in
troupe-run/infrastructure's
[development-workflow guide](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE).
