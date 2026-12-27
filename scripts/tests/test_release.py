"""Tests for scripts/catalogue.py's release checks: one per scenario of catalogue-validation's "Every listed plugin is a
release component" and "The release manifest records each plugin's version", and the published release config."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import catalogue  # noqa: E402
from test_catalogue import CONFIG, RELEASE_MANIFEST, REPOSITORY, SIGNOFF, Fixture, package  # noqa: E402


class ReleaseTests(Fixture):
    """The catalogue-validation scenarios for release-please's config and manifest."""

    def test_the_published_release_config_makes_each_plugin_a_component_writing_both_files(self) -> None:
        config = json.loads((REPOSITORY / CONFIG).read_text(encoding="utf-8"))
        marketplace = json.loads((REPOSITORY / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        names = [entry["name"] for entry in marketplace["plugins"]]
        self.assertEqual(names, ["troupe-coordination", "troupe-decisions", "troupe-rules"])
        self.assertEqual(config["packages"], {f"plugins/{name}": package(name) for name in names})
        self.assertEqual(config["signoff"], SIGNOFF)
        problems, _, _ = catalogue.validate(REPOSITORY)
        self.assertEqual([str(problem) for problem in problems], [])

    def test_docs_commits_release_a_plugin_and_chores_dont(self) -> None:
        config = json.loads((REPOSITORY / CONFIG).read_text(encoding="utf-8"))
        hidden = {section["type"] for section in config["changelog-sections"] if section.get("hidden")}
        shown = {section["type"] for section in config["changelog-sections"] if not section.get("hidden")}
        self.assertEqual(shown, {"feat", "fix", "perf", "revert", "docs"})
        self.assertEqual(hidden, {"deps", "style", "chore", "refactor", "test", "build", "ci"})

    def test_a_listed_plugin_with_no_release_files_names_both(self) -> None:
        self.add_plugin("x")
        (self.root / CONFIG).unlink()
        (self.root / RELEASE_MANIFEST).unlink()
        self.assert_only(
            f'{CONFIG}: file: is missing. Fix: add it, with "signoff" and one package per plugin (README, "Releases").',
            f"{RELEASE_MANIFEST}: file: is missing. Fix: add it, with each plugin's directory and its version "
            '(README, "Releases").',
        )

    def test_no_plugins_need_no_release_files(self) -> None:
        (self.root / CONFIG).unlink()
        (self.root / RELEASE_MANIFEST).unlink()
        self.assert_only()

    def test_a_plugin_with_no_component_is_named(self) -> None:
        self.add_plugin("x")
        self.write_release(config={"signoff": SIGNOFF, "packages": {}}, manifest={})
        self.assert_only(
            f"{CONFIG}: packages.plugins/x: is missing, so plugin 'x' is never released. Fix: add a package for it: "
            '"component": "x", "release-type": "simple" and its two extra files.'
        )

    def test_a_component_with_no_plugin_is_named(self) -> None:
        self.add_plugin("x")
        self.write_release(
            config={"signoff": SIGNOFF, "packages": {"plugins/x": package("x"), "plugins/gone": package("gone")}},
            manifest={"plugins/x": "0.1.0", "plugins/gone": "0.1.0"},
        )
        self.assert_only(
            f"{CONFIG}: packages.plugins/gone: isn't a listed plugin's directory. Fix: remove the package, or list "
            "its plugin in .claude-plugin/marketplace.json."
        )

    def test_a_component_that_doesnt_write_the_marketplace_is_named(self) -> None:
        self.add_plugin("x")
        broken = package("x")
        broken["extra-files"] = broken["extra-files"][:1]
        self.write_release(config={"signoff": SIGNOFF, "packages": {"plugins/x": broken}})
        self.assert_only(
            f"{CONFIG}: packages.plugins/x.extra-files: doesn't write the version into its entry in "
            ".claude-plugin/marketplace.json. Fix: add "
            '{"type": "json", "path": "/.claude-plugin/marketplace.json", '
            '"jsonpath": "$.plugins[?(@.name==\'x\')].version"}.'
        )

    def test_a_component_that_doesnt_write_plugin_json_is_named(self) -> None:
        self.add_plugin("x")
        broken = package("x")
        broken["extra-files"] = broken["extra-files"][1:]
        self.write_release(config={"signoff": SIGNOFF, "packages": {"plugins/x": broken}})
        self.assert_only(
            f"{CONFIG}: packages.plugins/x.extra-files: doesn't write the version into its plugin.json. Fix: add "
            '{"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"}.'
        )

    def test_a_marketplace_filter_naming_another_plugin_is_refused(self) -> None:
        self.add_plugin("x")
        self.write_release(config={"signoff": SIGNOFF, "packages": {"plugins/x": {**package("old"), "component": "x"}}})
        self.assertIn("doesn't write the version into its entry in .claude-plugin/marketplace.json", self.lines()[0])
        self.assertEqual(len(self.lines()), 1)

    def test_a_component_named_otherwise_and_another_release_type_are_refused(self) -> None:
        self.add_plugin("x")
        self.write_release(
            config={"signoff": SIGNOFF, "packages": {"plugins/x": {**package("x"), "component": "y", "release-type": "node"}}}
        )
        self.assert_only(
            f"{CONFIG}: packages.plugins/x.component: is 'y', not the plugin's name. Fix: set it to \"x\", which "
            "names its tags and changelog.",
            f"{CONFIG}: packages.plugins/x.release-type: is 'node', not 'simple'. Fix: set it to \"simple\": the "
            "version files are its extra files (design D1).",
        )

    def test_a_package_that_isnt_an_object_is_refused(self) -> None:
        self.add_plugin("x")
        self.write_release(config={"signoff": SIGNOFF, "packages": {"plugins/x": "x"}})
        self.assert_only(f'{CONFIG}: packages.plugins/x: isn\'t an object. Fix: make it an object with "component": "x".')

    def test_no_signoff_is_refused_naming_dco(self) -> None:
        for config in ({"packages": {"plugins/x": package("x")}}, {"signoff": " ", "packages": {"plugins/x": package("x")}}):
            with self.subTest(config=config):
                self.add_plugin("x")
                self.write_release(config=config)
                lines = self.lines()
                self.assertEqual(len(lines), 1)
                self.assertTrue(lines[0].startswith(f"{CONFIG}: signoff: is missing or empty, but main requires DCO"))

    def test_packages_that_arent_an_object_are_refused_and_the_manifest_is_checked_against_the_plugins(self) -> None:
        self.add_plugin("x")
        self.write_release(config={"signoff": SIGNOFF, "packages": []}, manifest={})
        self.assert_only(
            f"{CONFIG}: packages: is missing or isn't an object. Fix: make it an object with one package per plugin.",
            f"{RELEASE_MANIFEST}: plugins/x: is missing, but release-please-config.json has its package. "
            'Fix: add "plugins/x": "0.1.0".',
        )

    def test_a_config_or_manifest_that_isnt_an_object_or_json_is_refused(self) -> None:
        self.add_plugin("x")
        self.write_release(config="[]", manifest="{")
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], f'{CONFIG}: json: isn\'t a JSON object. Fix: make it an object with "signoff" and one package per plugin.')
        self.assertTrue(lines[1].startswith(f"{RELEASE_MANIFEST}: json: isn't valid JSON"))

    def test_a_version_bumped_by_hand_is_refused(self) -> None:
        self.add_plugin("x", version="0.3.0")
        self.write_release(manifest={"plugins/x": "0.2.0"})
        self.assert_only(
            f"{RELEASE_MANIFEST}: plugins/x: is '0.2.0', but plugin 'x' is at '0.3.0' in its plugin.json and "
            "marketplace entry. Fix: give all three the same version; release-please moves them together, so don't "
            "bump one by hand."
        )

    def test_a_manifest_key_with_no_package_and_a_missing_one_are_named(self) -> None:
        self.add_plugin("x")
        self.write_release(manifest={"plugins/y": "0.1.0"})
        self.assert_only(
            f"{RELEASE_MANIFEST}: plugins/x: is missing, but release-please-config.json has its package. "
            'Fix: add "plugins/x": "0.1.0".',
            f"{RELEASE_MANIFEST}: plugins/y: isn't a package in release-please-config.json. Fix: remove it, or add "
            "its package there.",
        )

    def test_a_manifest_version_that_isnt_one_is_refused(self) -> None:
        self.add_plugin("x")
        self.write_release(manifest={"plugins/x": 1})
        self.assert_only(
            f"{RELEASE_MANIFEST}: plugins/x: 1 isn't a version. Fix: write it as <major>.<minor>.<patch>."
        )

    def test_versions_that_disagree_between_plugin_json_and_entry_are_reported_once(self) -> None:
        self.add_plugin("x")
        self.write("plugins/x/.claude-plugin/plugin.json", json.dumps({"name": "x", "version": "0.2.0"}))
        self.assertEqual(len(self.lines()), 1)
        self.assertIn("plugin.json: version: is '0.2.0', but the marketplace lists", self.lines()[0])

    def test_files_shaped_like_a_release_pull_requests_are_valid(self) -> None:
        """The shape of a release of x to 0.3.0: both version files and the manifest at the new version, and a
        CHANGELOG in the plugin's directory. Written here by hand; release-please's own output on this repository's
        files was checked by running its JSON updater (the release-plugins change, task 2.2)."""
        self.add_plugin("x", version="0.3.0", manifest={"description": "X."})
        self.write("plugins/x/CHANGELOG.md", "# Changelog\n\n## [0.3.0](https://example.invalid) (2026-12-08)\n")
        self.assertEqual(json.loads((self.root / RELEASE_MANIFEST).read_text(encoding="utf-8")), {"plugins/x": "0.3.0"})
        self.assert_only()


if __name__ == "__main__":
    unittest.main()
