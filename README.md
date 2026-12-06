# claude-plugins
The troupe-run org's Claude Code plugin marketplace: the agent skills used to work on troupe-run, packaged as plugins.

The marketplace is called `troupe-run`, and its catalogue is [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).
It lists no plugins yet: they arrive with
[troupe-run/infrastructure#489](https://github.com/troupe-run/infrastructure/issues/489). A repository enables a plugin
in its project `.claude/settings.json`, through `extraKnownMarketplaces` and `enabledPlugins`.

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
(`scripts/catalogue.py`). A failure prints `check: <gate> failed` and what to fix.

Every change follows the path in the org's
[contributing guide](https://github.com/troupe-run/.github/blob/main/CONTRIBUTING.md): an issue, an OpenSpec change on
a branch named after it, and a pull request. Commits are
[Conventional Commits](https://www.conventionalcommits.org/) and carry a DCO sign-off: commit with `git commit -s`
(or fix a branch with `git rebase --signoff main`). Never type the `Signed-off-by:` line by hand. The rules the guard enforces are in
troupe-run/infrastructure's
[development-workflow guide](https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md).

## Licence

Apache-2.0. See [LICENSE](LICENSE).
