"""Tests for scripts/catalogue.py: one per catalogue-validation scenario, each on a fixture tree with one fault."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import catalogue  # noqa: E402

REPOSITORY = Path(__file__).resolve().parent.parent.parent

VALID_MANIFEST = {"name": "troupe-run", "owner": {"name": "troupe-run"}, "plugins": []}
SIGNOFF = "troupe-run-release[bot] <341990208+troupe-run-release[bot]@users.noreply.github.com>"
CONFIG = "release-please-config.json"
RELEASE_MANIFEST = ".release-please-manifest.json"


def package(name: str) -> dict[str, object]:
    """A valid release-please package for the plugin named name."""
    return {
        "release-type": "simple",
        "component": name,
        "extra-files": [
            {"type": "json", "path": ".claude-plugin/plugin.json", "jsonpath": "$.version"},
            {
                "type": "json",
                "path": "/.claude-plugin/marketplace.json",
                "jsonpath": f"$.plugins[?(@.name=='{name}')].version",
            },
        ],
    }


class Fixture(unittest.TestCase):
    """A temporary repository holding a valid, empty catalogue, which each test breaks one way."""

    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name).resolve()
        self.write_manifest(VALID_MANIFEST)

    def tearDown(self) -> None:
        self._directory.cleanup()

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_manifest(self, data: object, release: bool = True) -> None:
        """The marketplace manifest, and, unless release is False, release-please's config and manifest kept in
        step with it: a package for each entry with a "./" source, at the entry's version (or 0.1.0). A test of a
        release fault writes the release files after this."""
        self.write(".claude-plugin/marketplace.json", json.dumps(data))
        if not release:
            return
        entries = data.get("plugins") if isinstance(data, dict) else None
        packages: dict[str, object] = {}
        versions: dict[str, object] = {}
        for entry in entries if isinstance(entries, list) else []:
            source = entry.get("source") if isinstance(entry, dict) else None
            if isinstance(source, str) and source.startswith("./"):
                directory = source.removeprefix("./").rstrip("/")
                packages[directory] = package(str(entry.get("name")))
                version = entry.get("version")
                versions[directory] = version if isinstance(version, str) else "0.1.0"
        self.write_release(config={"signoff": SIGNOFF, "packages": packages}, manifest=versions)

    def write_release(self, config: object = None, manifest: object = None) -> None:
        if config is not None:
            self.write(CONFIG, config if isinstance(config, str) else json.dumps(config))
        if manifest is not None:
            self.write(RELEASE_MANIFEST, manifest if isinstance(manifest, str) else json.dumps(manifest))

    def write_skill(self, directory: str, frontmatter: str, body: str = "Body.\n") -> Path:
        return self.write(f"{directory}/SKILL.md", f"---\n{frontmatter}---\n{body}")

    def add_plugin(
        self, name: str, source: str | None = None, manifest: dict[str, object] | None = None, version: str = "0.1.0"
    ) -> None:
        """A listed plugin with its plugin.json (name and version, then manifest's keys), the same version in its
        entry, and its release package."""
        source = source or f"./plugins/{name}"
        (self.root / source).mkdir(parents=True, exist_ok=True)
        self.write(f"{source}/.claude-plugin/plugin.json", json.dumps({"name": name, "version": version, **(manifest or {})}))
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": name, "source": source, "version": version}]})

    def plugin_directory(self, directory: str, name: str, version: str = "0.1.0") -> None:
        """A plugin's directory with a valid plugin.json, for a test that writes the entry itself."""
        self.write(f"{directory}/.claude-plugin/plugin.json", json.dumps({"name": name, "version": version}))

    def lines(self) -> list[str]:
        problems, _, _ = catalogue.validate(self.root)
        return [str(problem) for problem in problems]

    def assert_only(self, *expected: str) -> None:
        self.assertEqual(self.lines(), list(expected))


class ReportingTests(Fixture):
    def test_two_faults_in_two_files_are_both_reported_and_fail_the_run(self) -> None:
        self.write_manifest({"name": "troupe-run", "plugins": []})
        self.write_skill("skills/tidy", "name: tidy\ndescription: ''\n")
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith(".claude-plugin/marketplace.json: owner: is missing."))
        self.assertTrue(lines[1].startswith("skills/tidy/SKILL.md: description: is missing or empty."))
        with redirect_stdout(io.StringIO()) as out:
            code = catalogue.main(["--root", str(self.root)])
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue().splitlines()[-1], "catalogue: 2 problems")

    def test_a_valid_catalogue_exits_0_and_says_what_it_checked(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies. Use when untidy.\n")
        with redirect_stdout(io.StringIO()) as out:
            code = catalogue.main(["--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().splitlines(), ["catalogue: the manifest and 1 skill are valid"])


class ManifestTests(Fixture):
    def test_a_missing_manifest_is_an_error_naming_what_it_must_declare(self) -> None:
        (self.root / ".claude-plugin/marketplace.json").unlink()
        self.assert_only(
            ".claude-plugin/marketplace.json: file: is missing. Fix: add it, declaring \"name\": \"troupe-run\", "
            'an "owner" with a "name", and "plugins".'
        )

    def test_a_misspelt_plugins_key_is_unknown_and_plugins_is_missing(self) -> None:
        self.write_manifest({"name": "troupe-run", "owner": {"name": "troupe-run"}, "plugin": []})
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertIn(".claude-plugin/marketplace.json: plugin: isn't a key this file takes; it takes ", lines[0])
        self.assertIn("plugins", lines[0].split("it takes ")[1])
        self.assertTrue(lines[1].startswith(".claude-plugin/marketplace.json: plugins: is missing."))

    def test_a_repeated_key_is_refused_rather_than_one_value_kept(self) -> None:
        self.write(
            ".claude-plugin/marketplace.json",
            '{"name": "troupe-run", "name": "other", "owner": {"name": "troupe-run"}, "plugins": []}',
        )
        self.assert_only(".claude-plugin/marketplace.json: name: appears twice in one of the file's objects. Fix: keep one.")

    def test_the_published_manifest_with_no_plugins_is_valid(self) -> None:
        self.assert_only()

    def test_this_repositorys_manifest_is_the_published_one(self) -> None:
        data = json.loads((REPOSITORY / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], catalogue.MARKETPLACE_NAME)
        self.assertEqual(data["owner"], {"name": "troupe-run"})

    def test_another_marketplace_name_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "name": "troupe"})
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith(".claude-plugin/marketplace.json: name: is 'troupe', but this repository"))

    def test_an_empty_owner_name_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "owner": {"name": " "}})
        self.assertEqual(len(self.lines()), 1)
        self.assertIn("owner.name: is missing or empty", self.lines()[0])

    def test_an_unknown_owner_key_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "owner": {"name": "troupe-run", "mail": "x"}})
        self.assertIn("owner.mail: isn't a key owner takes", self.lines()[0])

    def test_invalid_json_is_reported(self) -> None:
        self.write(".claude-plugin/marketplace.json", "{")
        self.assertIn("json: isn't valid JSON", self.lines()[0])


class PluginEntryTests(Fixture):
    def test_a_plugin_from_elsewhere_is_refused(self) -> None:
        self.write_manifest(
            {**VALID_MANIFEST, "plugins": [{"name": "x", "source": {"source": "github", "repo": "someone/plugin"}}]}
        )
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertIn(
            "plugins[0].source: isn't a relative path: the marketplace lists only plugins kept in this repository",
            lines[0],
        )

    def test_a_source_with_a_dot_dot_segment_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/../../elsewhere"}]})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[0].source: './plugins/../../elsewhere' has a '..' segment. "
            "Fix: name a directory inside this repository without '..'."
        )

    def test_a_source_without_dot_slash_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "plugins/x"}]})
        self.assertIn("doesn't start with './'", self.lines()[0])

    def test_a_missing_plugin_directory_is_named(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "absent", "source": "./plugins/absent"}]})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[0].source: './plugins/absent' isn't a directory. "
            "Fix: create the plugin's directory, or correct the path."
        )

    def test_a_link_out_of_the_repository_is_refused(self) -> None:
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        (self.root / "plugins").mkdir()
        (self.root / "plugins/out").symlink_to(outside.name, target_is_directory=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "out", "source": "./plugins/out"}]})
        self.assertIn("leaves the repository", self.lines()[0])

    def test_two_names_for_one_plugin_are_refused(self) -> None:
        self.add_plugin("troupe-decisions", manifest={"name": "decisions"})
        self.assert_only(
            "plugins/troupe-decisions/.claude-plugin/plugin.json: name: is 'decisions', but the marketplace lists "
            "this plugin as 'troupe-decisions'. Fix: use one name in both."
        )

    def test_a_matching_plugin_manifest_is_valid(self) -> None:
        self.add_plugin("troupe-decisions", manifest={"name": "troupe-decisions", "description": "Decisions."})
        self.assert_only()

    def test_an_unknown_plugin_manifest_key_is_refused(self) -> None:
        self.add_plugin("troupe-decisions", manifest={"name": "troupe-decisions", "descripton": "x"})
        self.assertIn("plugin.json: descripton: isn't a key this file takes", self.lines()[0])

    def test_two_entries_with_one_name_are_refused(self) -> None:
        self.plugin_directory("plugins/a", "troupe-decisions")
        self.plugin_directory("plugins/b", "troupe-decisions")
        entries = [
            {"name": "troupe-decisions", "source": "./plugins/a", "version": "0.1.0"},
            {"name": "troupe-decisions", "source": "./plugins/b", "version": "0.1.0"},
        ]
        self.write_manifest({**VALID_MANIFEST, "plugins": entries})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[1].name: 'troupe-decisions' is already another entry's name. "
            "Fix: give each plugin its own name."
        )

    def test_an_entry_name_that_isnt_kebab_case_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "Troupe_X", "source": "./plugins/x"}]})
        self.assertIn("plugins[0].name: 'Troupe_X' isn't kebab-case", self.lines()[0])

    def test_an_unknown_entry_key_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "tag": []}]})
        self.assertIn("plugins[0].tag: isn't a key plugins[0] takes", self.lines()[0])

    def test_an_entry_field_of_the_wrong_type_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "strict": "no"}]})
        self.assertIn("plugins[0].strict: isn't true or false", self.lines()[0])

    def test_a_source_of_dot_alone_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "."}]})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[0].source: '.' doesn't start with './'. "
            "Fix: write it as \"./<the plugin's directory>\"."
        )

    def test_a_source_naming_the_repositorys_root_is_refused(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./"}]})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[0].source: './' is the repository's root. "
            "Fix: give the plugin a directory of its own."
        )

    def test_a_badly_named_entrys_plugin_manifest_is_still_checked(self) -> None:
        (self.root / "plugins/x/.claude-plugin").mkdir(parents=True)
        self.write("plugins/x/.claude-plugin/plugin.json", json.dumps({"name": "x", "version": "0.1.0", "bogus": 1}))
        self.write_manifest(
            {**VALID_MANIFEST, "plugins": [{"name": "Bad_X", "source": "./plugins/x", "version": "0.1.0"}]}
        )
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertIn("plugins[0].name: 'Bad_X' isn't kebab-case", lines[0])
        self.assertIn("plugins/x/.claude-plugin/plugin.json: bogus: isn't a key this file takes", lines[1])

    def test_an_entry_version_that_differs_from_plugin_json_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write("plugins/x/.claude-plugin/plugin.json", json.dumps({"name": "x", "version": "0.2.0"}))
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "version": "0.1.0"}]})
        self.assert_only(
            "plugins/x/.claude-plugin/plugin.json: version: is '0.2.0', but the marketplace lists this plugin at "
            "'0.1.0'. Fix: give both the same version."
        )

    def test_an_entry_version_that_matches_plugin_json_is_valid(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write("plugins/x/.claude-plugin/plugin.json", json.dumps({"name": "x", "version": "0.1.0"}))
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "version": "0.1.0"}]})
        self.assert_only()

    def test_an_entry_with_no_version_is_refused(self) -> None:
        self.plugin_directory("plugins/x", "x")
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x"}]})
        self.assert_only(
            ".claude-plugin/marketplace.json: plugins[0].version: is missing. Fix: add the plugin's version, the "
            "same as its plugin.json's; release-please moves both."
        )

    def test_a_plugin_json_with_no_version_is_refused(self) -> None:
        self.write("plugins/x/.claude-plugin/plugin.json", json.dumps({"name": "x"}))
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "version": "0.1.0"}]})
        self.assert_only(
            "plugins/x/.claude-plugin/plugin.json: version: is missing. Fix: add the plugin's version, the same as "
            "its marketplace entry's."
        )

    def test_a_listed_plugin_with_no_plugin_json_is_refused(self) -> None:
        (self.root / "plugins/x").mkdir(parents=True)
        self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "version": "0.1.0"}]})
        self.assert_only(
            "plugins/x/.claude-plugin/plugin.json: file: is missing. Fix: add it with \"name\": \"x\" and the "
            "plugin's \"version\"."
        )

    def test_a_version_that_isnt_major_minor_patch_is_refused_in_either_place(self) -> None:
        for bad in ("latest", "1.0", "01.0.0", "1.0.0-rc.1", "v1.0.0"):
            with self.subTest(version=bad):
                self.add_plugin("x", manifest={"version": bad})
                self.assertIn(
                    f"plugins/x/.claude-plugin/plugin.json: version: {bad!r} isn't a version. "
                    "Fix: write it as <major>.<minor>.<patch>.",
                    self.lines(),
                )
                self.plugin_directory("plugins/x", "x")
                self.write_manifest({**VALID_MANIFEST, "plugins": [{"name": "x", "source": "./plugins/x", "version": bad}]})
                self.assertIn(
                    f".claude-plugin/marketplace.json: plugins[0].version: {bad!r} isn't a version. "
                    "Fix: write it as <major>.<minor>.<patch>.",
                    self.lines(),
                )

    def test_a_version_of_two_digit_parts_is_valid(self) -> None:
        self.add_plugin("x", version="10.20.30")
        self.assert_only()

    def test_inputs_reads_a_manifest_whose_plugins_isnt_an_array_without_failing(self) -> None:
        self.write_manifest({**VALID_MANIFEST, "plugins": None})
        self.assertEqual(
            catalogue.inputs(self.root),
            [self.root / ".claude-plugin/marketplace.json", self.root / CONFIG, self.root / RELEASE_MANIFEST],
        )


class SkillFrontmatterTests(Fixture):
    def test_openspecs_generated_skills_in_this_repository_are_valid_and_each_checked_once(self) -> None:
        files = catalogue.skill_files(REPOSITORY)
        openspec = [path for path in files if path.parent.name.startswith("openspec-")]
        self.assertEqual(len(openspec), 6)
        self.assertEqual(len({path.resolve() for path in openspec}), 6)
        self.assertTrue(all(path.relative_to(REPOSITORY).parts[0] == ".agents" for path in openspec))
        problems, _, _ = catalogue.validate(REPOSITORY)
        self.assertEqual([str(problem) for problem in problems], [])

    def test_a_link_with_its_targets_name_is_checked_once(self) -> None:
        self.write_skill(".agents/skills/tidy", "name: tidy\ndescription: Tidies.\n")
        (self.root / ".claude/skills").mkdir(parents=True)
        (self.root / ".claude/skills/tidy").symlink_to("../../.agents/skills/tidy", target_is_directory=True)
        self.assertEqual(len(catalogue.skill_files(self.root)), 1)
        self.assert_only()

    def test_a_link_named_differently_from_its_target_is_checked_under_its_own_name(self) -> None:
        self.write_skill(".agents/skills/tidy", "name: tidy\ndescription: Tidies.\n")
        (self.root / ".claude/skills").mkdir(parents=True)
        (self.root / ".claude/skills/neat").symlink_to("../../.agents/skills/tidy", target_is_directory=True)
        self.assert_only(
            ".claude/skills/neat/SKILL.md: name: is 'tidy', but the skill's directory is 'neat'. "
            "Fix: make the name and the directory the same."
        )

    def test_a_link_loop_is_walked_into_once_not_to_the_os_link_limit(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\n")
        (self.root / "skills/tidy/again").symlink_to("..", target_is_directory=True)
        walked: list[str] = []
        real_walk = os.walk

        def counting_walk(*args: object, **kwargs: object) -> Iterator[tuple[str, list[str], list[str]]]:
            for step in real_walk(*args, **kwargs):  # type: ignore[call-overload]
                walked.append(step[0])
                yield step

        with mock.patch.object(catalogue.os, "walk", counting_walk):
            self.assertEqual(len(catalogue.skill_files(self.root)), 1)
        # root, .claude-plugin, skills, skills/tidy, and skills/tidy/again (which is skills again, so not
        # descended). Without the guard, the walk goes on until the OS refuses the path.
        self.assertEqual(len(walked), 5)

    def test_skill_files_under_git_and_openspec_are_not_skills(self) -> None:
        self.write(".git/x/SKILL.md", "not a skill")
        self.write("openspec/changes/x/SKILL.md", "not a skill")
        self.assertEqual(catalogue.skill_files(self.root), [])

    def test_a_skill_without_frontmatter_is_refused(self) -> None:
        self.write("skills/tidy/SKILL.md", "# Tidy\n")
        self.assert_only(
            "skills/tidy/SKILL.md: frontmatter: is missing: the file must start with a '---' line and close the "
            "frontmatter with another. Fix: add frontmatter with name and description."
        )

    def test_unclosed_frontmatter_is_refused(self) -> None:
        self.write("skills/tidy/SKILL.md", "---\nname: tidy\n")
        self.assertIn("frontmatter: is missing", self.lines()[0])

    def test_frontmatter_that_isnt_a_mapping_is_refused(self) -> None:
        self.write_skill("skills/tidy", "- a\n- b\n")
        self.assertIn("frontmatter: isn't a YAML mapping", self.lines()[0])

    def test_invalid_yaml_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: [tidy\n")
        self.assertIn("frontmatter: isn't valid YAML", self.lines()[0])

    def test_a_repeated_frontmatter_key_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\nname: tidy\ndescription: Tidies.\n")
        self.assert_only("skills/tidy/SKILL.md: name: appears twice in one of the frontmatter's mappings. Fix: keep one.")

    def test_a_name_that_doesnt_match_its_directory_is_refused(self) -> None:
        self.write_skill("skills/discuss-decision", "name: discuss\ndescription: Discusses.\n")
        self.assert_only(
            "skills/discuss-decision/SKILL.md: name: is 'discuss', but the skill's directory is 'discuss-decision'. "
            "Fix: make the name and the directory the same."
        )

    def test_a_name_in_the_wrong_format_is_refused(self) -> None:
        self.write_skill("skills/Bad_Name", "name: Bad_Name\ndescription: Bad.\n")
        self.assert_only(
            "skills/Bad_Name/SKILL.md: name: 'Bad_Name' isn't a skill name: 1 to 64 lowercase letters, digits and "
            "single hyphens, not starting or ending with a hyphen. Fix: rename it, and its directory to match."
        )

    def test_names_with_double_or_edge_hyphens_or_over_64_characters_are_refused(self) -> None:
        for name in ("a--b", "-a", "a-", "a" * 65):
            with self.subTest(name=name):
                self.write_skill(f"skills/{name}", f"name: '{name}'\ndescription: D.\n")
                self.assertIn("isn't a skill name", self.lines()[0])
                (self.root / f"skills/{name}/SKILL.md").unlink()

    def test_a_missing_name_is_refused(self) -> None:
        self.write_skill("skills/tidy", "description: Tidies.\n")
        self.assert_only("skills/tidy/SKILL.md: name: is missing. Fix: add name: tidy.")

    def test_a_description_over_1024_characters_is_refused(self) -> None:
        self.write_skill("skills/tidy", f"name: tidy\ndescription: {'d' * 1025}\n")
        self.assert_only(
            "skills/tidy/SKILL.md: description: is 1025 characters, over the limit of 1024. Fix: shorten it."
        )

    def test_a_description_the_listing_would_cut_is_refused(self) -> None:
        self.write_skill("skills/tidy", f"name: tidy\ndescription: {'d' * 1000}\nwhen_to_use: {'w' * 600}\n")
        self.assert_only(
            "skills/tidy/SKILL.md: description: with when_to_use is 1600 characters, over the 1536 Claude Code's "
            "skill listing keeps. Fix: shorten them."
        )

    def test_a_folded_description_is_read_as_yaml_reads_it(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: >\n  Tidies things.\n  Use when untidy.\n")
        self.assert_only()

    def test_a_misspelt_key_is_unknown_and_lists_the_keys_a_skill_takes(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\ndisable-model-invokation: true\n")
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(
            lines[0].startswith("skills/tidy/SKILL.md: disable-model-invokation: isn't a key this file takes; it takes")
        )
        self.assertIn("disable-model-invocation", lines[0])

    def test_a_quoted_boolean_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nuser-invocable: 'false'\n")
        self.assert_only(
            "skills/tidy/SKILL.md: user-invocable: takes true or false. Fix: make it true or false, or remove it."
        )

    def test_every_claude_code_key_with_a_value_of_its_type_is_valid(self) -> None:
        self.write_skill(
            "skills/tidy",
            "name: tidy\ndescription: Tidies.\nlicense: Apache-2.0\ncompatibility: Requires git.\n"
            "metadata:\n  author: troupe-run\n  version: '1.0'\nallowed-tools: Bash(git:*) Read\n"
            "when_to_use: When untidy.\nargument-hint: '[path]'\narguments: [path]\n"
            "disable-model-invocation: yes\nuser-invocable: true\ndisallowed-tools: [Write]\nmodel: inherit\n"
            "effort: high\ncontext: fork\nagent: Explore\nbackground: false\nhooks: {}\npaths: 'docs/**'\n"
            "shell: bash\n",
        )
        self.assert_only()

    def test_a_metadata_value_that_isnt_a_string_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nmetadata:\n  version: 1.0\n")
        self.assertIn("metadata: takes a mapping of strings to strings", self.lines()[0])

    def test_an_effort_outside_its_values_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\neffort: extreme\n")
        self.assertIn("effort: takes one of low, medium, high, xhigh, max", self.lines()[0])

    def test_compatibility_over_500_characters_is_refused(self) -> None:
        self.write_skill("skills/tidy", f"name: tidy\ndescription: Tidies.\ncompatibility: {'c' * 501}\n")
        self.assertIn("compatibility: takes a string of 1 to 500 characters", self.lines()[0])

    def test_a_key_that_isnt_a_plain_value_is_reported_not_a_crash(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\n? [a, b]\n: x\n")
        self.assert_only(
            "skills/tidy/SKILL.md: frontmatter: has a key that isn't a plain value (['a', 'b']). "
            "Fix: write keys as plain words."
        )

    def test_a_merge_keys_value_may_be_overridden(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nmetadata:\n  <<: {author: a}\n  author: b\n")
        self.assert_only()

    def test_a_key_written_twice_in_a_nested_mapping_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nmetadata:\n  a: x\n  a: y\n")
        self.assert_only("skills/tidy/SKILL.md: a: appears twice in one of the frontmatter's mappings. Fix: keep one.")

    def test_a_key_written_twice_in_a_merged_mapping_is_refused(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nmetadata:\n  <<: {a: x, a: y}\n  b: z\n")
        self.assert_only("skills/tidy/SKILL.md: a: appears twice in one of the frontmatter's mappings. Fix: keep one.")

    def test_a_mapping_that_merges_itself_is_read_not_a_crash(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: Tidies.\nmetadata: &a\n  <<: *a\n  b: c\n")
        self.assert_only()

    def test_a_byte_order_mark_is_named_not_reported_as_missing_frontmatter(self) -> None:
        self.write("skills/tidy/SKILL.md", "\ufeff---\nname: tidy\ndescription: Tidies.\n---\n")
        self.assert_only(
            "skills/tidy/SKILL.md: file: starts with a byte-order mark, before the frontmatter's '---'. "
            "Fix: save it as UTF-8 without one."
        )

    def test_a_description_yaml_reads_as_a_date_is_reported_as_not_a_string(self) -> None:
        self.write_skill("skills/tidy", "name: tidy\ndescription: 2024-01-01\n")
        self.assert_only("skills/tidy/SKILL.md: description: isn't a string (YAML read it as date). Fix: quote it.")


def event_table(**changes: object) -> dict[str, object]:
    """A valid event table with two events and a reply, changed by the given top-level keys."""
    table: dict[str, object] = {
        "version": 1,
        "handlings": {name: f"What {name} does." for name in ("act", "raise", "hold", "ignore")},
        "events": {
            "slot: request": {"from": "worker", "handling": "act", "meaning": "Asks for the slot."},
            "finding": {"from": "worker", "handling": "hold", "meaning": "Something seen."},
        },
        "replies": {"slot: go": {"from": "orchestrator", "meaning": "Gives the slot."}},
    }
    table.update(changes)
    return table


TABLE = "plugins/coord/contract/events.json"


class EventTableTests(Fixture):
    """The catalogue-validation scenarios for a plugin's contract/events.json and its event lines."""

    def add_table(self, table: object, document: str = "") -> None:
        self.add_plugin("coord")
        self.write(TABLE, table if isinstance(table, str) else json.dumps(table))
        if document:
            self.write("plugins/coord/skills/w/README.md", document)

    # --- The table ---

    def test_the_published_event_table_is_valid_and_its_docs_hold_event_lines_the_scan_reads(self) -> None:
        directory = REPOSITORY / "plugins/troupe-coordination"
        self.assertIn(directory / "contract/events.json", catalogue.inputs(REPOSITORY))
        problems, _, _ = catalogue.validate(REPOSITORY)
        self.assertEqual([str(problem) for problem in problems], [])
        # The scan reads real event lines there: with no names defined, each would be reported.
        report = catalogue.Report()
        for document in catalogue.event_documents(directory):
            catalogue.check_event_lines(REPOSITORY, document, set(), report)
        self.assertGreater(len(report.problems), 5)

    def test_a_well_formed_table_with_defined_event_lines_is_valid(self) -> None:
        self.add_table(event_table(), "Send `#<n> slot: request`, then `#12 finding: unexpected slot: go`.\n")
        self.assert_only()

    def test_tooling_is_a_sender_an_event_may_have(self) -> None:
        events = {"pr changed": {"from": "tooling", "handling": "act", "meaning": "A pull request changed."}}
        self.add_table(event_table(events=events))
        self.assert_only()

    def test_an_unknown_handling_names_the_event_and_the_four_handlings(self) -> None:
        events = {"finding": {"from": "worker", "handling": "later", "meaning": "Something seen."}}
        self.add_table(event_table(events=events))
        self.assert_only(
            f"{TABLE}: events['finding'].handling: is 'later'; the handlings are act, raise, hold, ignore. "
            "Fix: use one of them."
        )

    def test_a_missing_meaning_is_named(self) -> None:
        self.add_table(event_table(events={"finding": {"from": "worker", "handling": "hold"}}))
        self.assert_only(f"{TABLE}: events['finding'].meaning: is missing. Fix: add 'meaning'.")

    def test_an_empty_meaning_is_refused(self) -> None:
        self.add_table(event_table(events={"finding": {"from": "worker", "handling": "hold", "meaning": " "}}))
        self.assert_only(
            f"{TABLE}: events['finding'].meaning: isn't a non-empty string. Fix: say what the message means."
        )

    def test_a_name_in_both_events_and_replies_is_refused(self) -> None:
        replies = {"finding": {"from": "orchestrator", "meaning": "Also a reply."}}
        self.add_table(event_table(replies=replies))
        self.assert_only(
            f"{TABLE}: replies['finding']: is also an event, so an event line naming it could be read two ways. "
            "Fix: give the reply a name no event has."
        )

    def test_an_unknown_top_level_key_is_refused(self) -> None:
        self.add_table(event_table(evnts={}))
        self.assertEqual(len(self.lines()), 1)
        self.assertIn(f"{TABLE}: evnts: isn't a key this file takes", self.lines()[0])

    def test_an_unknown_key_in_an_event_or_a_reply_is_refused(self) -> None:
        events = {"finding": {"from": "worker", "handling": "hold", "meaning": "M.", "urgent": True}}
        replies = {"slot: go": {"from": "orchestrator", "meaning": "M.", "handling": "act"}}
        self.add_table(event_table(events=events, replies=replies))
        lines = self.lines()
        self.assertEqual(len(lines), 2)
        self.assertIn(f"{TABLE}: events['finding'].urgent: isn't a key", lines[0])
        self.assertIn(f"{TABLE}: replies['slot: go'].handling: isn't a key", lines[1])

    def test_a_missing_required_key_is_named(self) -> None:
        table = event_table()
        del table["handlings"]
        self.add_table(table)
        self.assert_only(
            f"{TABLE}: handlings: is missing. Fix: add 'handlings', as the catalogue-validation spec describes."
        )

    def test_an_empty_events_object_is_refused(self) -> None:
        self.add_table(event_table(events={}, replies={}), "`#12 needs: x`\n")
        self.assert_only(
            f"{TABLE}: events: is empty. Fix: define the events the skills send.",
            "plugins/coord/skills/w/README.md: line 1: `#12 needs: x` names no message the event table defines. "
            "Fix: start it with one of the table's names (it defines none), or with a placeholder in angle brackets.",
        )

    def test_a_version_other_than_the_number_1_is_refused(self) -> None:
        for version, shown in ((2, "2"), (True, "True"), ("1", "'1'")):
            with self.subTest(version=version):
                self.add_table(event_table(version=version))
                self.assert_only(f"{TABLE}: version: is {shown}, not 1. Fix: set it to the number 1.")

    def test_a_handling_left_out_or_added_is_named(self) -> None:
        handlings = {"act": "A.", "raise": "R.", "hold": "H.", "later": "L."}
        self.add_table(event_table(handlings=handlings))
        self.assert_only(
            f"{TABLE}: handlings['ignore']: is missing. Fix: add it, saying what the orchestrator does.",
            f"{TABLE}: handlings['later']: isn't a handling; the handlings are act, raise, hold, ignore. "
            "Fix: remove it, or correct its spelling.",
        )

    def test_a_handling_whose_text_isnt_a_string_is_refused(self) -> None:
        self.add_table(event_table(handlings={"act": "A.", "raise": "R.", "hold": "H.", "ignore": 1}))
        self.assert_only(
            f"{TABLE}: handlings['ignore']: isn't a non-empty string. Fix: say what the orchestrator does."
        )

    def test_a_group_that_isnt_an_object_is_refused(self) -> None:
        for key in ("handlings", "events", "replies"):
            with self.subTest(key=key):
                self.add_table(event_table(**{key: []}))
                self.assertIn(f"{TABLE}: {key}: isn't an object.", self.lines()[0])

    def test_a_message_that_isnt_an_object_is_refused(self) -> None:
        self.add_table(event_table(events={"finding": "Something seen."}))
        self.assertIn(f"{TABLE}: events['finding']: isn't an object.", self.lines()[0])

    def test_a_table_that_isnt_an_object_is_refused(self) -> None:
        self.add_table("[]")
        self.assertIn(f"{TABLE}: json: isn't a JSON object.", self.lines()[0])

    def test_a_table_that_isnt_json_is_reported(self) -> None:
        self.add_table("{")
        self.assertIn(f"{TABLE}: json: isn't valid JSON", self.lines()[0])

    def test_a_repeated_key_in_the_table_is_refused(self) -> None:
        self.add_table('{"version": 1, "version": 1, "handlings": {}, "events": {}}')
        self.assert_only(f"{TABLE}: version: appears twice in one of the file's objects. Fix: keep one.")

    def test_an_event_or_reply_from_the_wrong_sender_is_refused(self) -> None:
        events = {"finding": {"from": "orchestrator", "handling": "hold", "meaning": "M."}}
        replies = {"slot: go": {"from": "worker", "meaning": "Gives the slot."}}
        self.add_table(event_table(events=events, replies=replies))
        self.assert_only(
            f"{TABLE}: events['finding'].from: is 'orchestrator'. Fix: set it to 'worker' or 'tooling'.",
            f"{TABLE}: replies['slot: go'].from: is 'worker'. Fix: set it to 'orchestrator'.",
        )

    def test_a_name_with_a_backtick_or_edge_spaces_is_refused(self) -> None:
        for name in ("a`b", " finding", ""):
            with self.subTest(name=name):
                self.add_table(event_table(events={name: {"from": "worker", "handling": "hold", "meaning": "M."}}))
                self.assertEqual(
                    self.lines(),
                    [
                        f"{TABLE}: events[{name!r}]: isn't a usable name. "
                        "Fix: give it a name with no backtick or edge spaces."
                    ],
                )

    # --- Event lines ---

    def test_an_old_event_name_is_reported_with_its_file_and_line(self) -> None:
        self.add_table(event_table(), "Intro.\n\nSend `#<n> needs: <command>` to the owner.\n")
        self.assert_only(
            "plugins/coord/skills/w/README.md: line 3: `#<n> needs: <command>` names no message the event table "
            "defines. Fix: start it with one of `finding`, `slot: go`, `slot: request`, or with a placeholder in "
            "angle brackets."
        )

    def test_a_defined_name_followed_by_a_detail_is_valid(self) -> None:
        self.add_table(event_table(), "`#<n> finding: unexpected slot: go`\n")
        self.assert_only()

    def test_the_longest_defined_name_decides_not_a_shorter_one(self) -> None:
        events = {
            "slot": {"from": "worker", "handling": "act", "meaning": "M."},
            "slot: request": {"from": "worker", "handling": "act", "meaning": "M."},
        }
        self.add_table(event_table(events=events, replies={}), "`#12 slot: request`\n\n`#12 slot: requested`\n")
        # `slot` followed by `: requested` would pass under any-match; the longest name, `slot: request`, doesn't.
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertIn("line 3: `#12 slot: requested` names no message", lines[0])

    def test_a_span_wrapped_onto_a_second_line_is_read_whole(self) -> None:
        self.add_table(event_table(), "First line `#<n> needs:\n<command>` wraps.\n")
        lines = self.lines()
        self.assertEqual(len(lines), 1)
        self.assertIn("line 1: `#<n> needs: <command>` names no message", lines[0])

    def test_a_placeholder_and_a_bare_issue_are_not_event_lines(self) -> None:
        self.add_table(event_table(), "`#<n> <event>: <detail>`, `#<n> ` and `<repo>#<n> <event>`.\n")
        self.assert_only()

    def test_an_unclosed_angle_bracket_is_not_a_placeholder(self) -> None:
        self.add_table(event_table(), "`#12 <oops`\n")
        self.assertIn("`#12 <oops` names no message", self.lines()[0])

    def test_an_issue_with_no_space_after_it_is_not_an_event_line(self) -> None:
        self.add_table(event_table(), "See `troupe#643` and `#12`.\n")
        self.assert_only()

    def test_a_repository_qualified_issue_is_an_event_line(self) -> None:
        for issue in ("infrastructure#489", "troupe-run/infrastructure#489"):
            with self.subTest(issue=issue):
                self.add_table(event_table(), f"`{issue} blocked: x`\n")
                self.assertIn(f"`{issue} blocked: x` names no message", self.lines()[0])

    def test_a_fenced_block_is_not_scanned_and_lines_after_it_keep_their_numbers(self) -> None:
        self.add_table(event_table(), "~~~text\n`#<n> needs: x`\n~~~\n\n`#<n> needs: y`\n")
        self.assertEqual(len(self.lines()), 1)
        self.assertIn("README.md: line 5: `#<n> needs: y`", self.lines()[0])

    def test_a_fence_line_with_an_info_string_doesnt_close_a_fence(self) -> None:
        self.add_table(event_table(), "```\nshown\n```python\n`#12 needs: x`\n```\n")
        self.assert_only()

    def test_an_escaped_backtick_opens_no_span(self) -> None:
        self.add_table(event_table(), "Use \\`#12 x\\` literally.\n")
        self.assert_only()

    def test_an_escaped_backslash_leaves_the_backtick_after_it_opening_a_span(self) -> None:
        self.add_table(event_table(), "A path \\\\`#12 needs: x` here.\n")
        self.assertIn("line 1: `#12 needs: x` names no message", self.lines()[0])

    def test_the_rest_of_a_run_after_an_escaped_backtick_still_opens_a_span(self) -> None:
        self.add_table(event_table(), "A literal \\``#12 needs: x` here.\n")
        self.assertIn("line 1: `#12 needs: x` names no message", self.lines()[0])

    def test_a_backtick_line_whose_info_string_has_a_backtick_opens_no_fence(self) -> None:
        self.add_table(event_table(), "```x`y\n\n`#12 needs: x`\n")
        self.assertIn("line 3: `#12 needs: x` names no message", self.lines()[0])

    def test_a_whitespace_only_line_ends_a_span_s_paragraph(self) -> None:
        self.add_table(event_table(), "A stray ` here.\n  \nThen `#12 needs: x`.\n")
        self.assertIn("line 3: `#12 needs: x` names no message", self.lines()[0])

    def test_a_plugin_without_a_table_has_no_event_lines_checked(self) -> None:
        self.add_plugin("coord")
        self.write("plugins/coord/README.md", "`#<n> needs: x`\n")
        self.assert_only()

    def test_the_changelog_release_please_writes_isnt_scanned_but_one_deeper_is(self) -> None:
        self.add_table(event_table())
        self.write("plugins/coord/CHANGELOG.md", "### Documentation\n\n* quote `#12 needs: x` in the worker skill\n")
        self.assert_only()
        self.assertNotIn(self.root / "plugins/coord/CHANGELOG.md", catalogue.inputs(self.root))
        self.write("plugins/coord/skills/w/CHANGELOG.md", "`#12 needs: x`\n")
        self.assertEqual(len(self.lines()), 1)
        self.assertTrue(self.lines()[0].startswith("plugins/coord/skills/w/CHANGELOG.md: line 1: `#12 needs: x`"))

    def test_inputs_lists_the_table_and_the_plugins_markdown(self) -> None:
        self.add_table(event_table(), "`#<n> finding`\n")
        self.assertEqual(
            catalogue.inputs(self.root),
            [
                self.root / ".claude-plugin/marketplace.json",
                self.root / CONFIG,
                self.root / RELEASE_MANIFEST,
                self.root / "plugins/coord/.claude-plugin/plugin.json",
                self.root / "plugins/coord/hooks/hooks.json",
                self.root / TABLE,
                self.root / "plugins/coord/skills/w/README.md",
            ],
        )


if __name__ == "__main__":
    unittest.main()
