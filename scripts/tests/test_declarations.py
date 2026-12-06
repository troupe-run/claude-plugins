"""Tests for the repository's own declarations, which the delivered guard and quality gates read:
scripts/check-paths.toml (design D9) and quality-gates.toml (design D8)."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
import tomllib
import unittest
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import catalogue  # noqa: E402

REPOSITORY = Path(__file__).resolve().parent.parent.parent
CHECK_PATHS = REPOSITORY / "scripts" / "check-paths.toml"
QUALITY_GATES = REPOSITORY / "quality-gates.toml"
GUARD = REPOSITORY / "scripts" / "guard.py"


def skipped(path: str, entries: list[str]) -> bool:
    """The guard's matching: `dir/**` is a prefix, anything else an exact path."""
    return any(path.startswith(entry[:-2]) if entry.endswith("/**") else path == entry for entry in entries)


class CheckPathsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.declaration = tomllib.loads(CHECK_PATHS.read_text(encoding="utf-8"))

    def test_it_is_version_1_with_only_a_skip_group_that_skips_only_openspec(self) -> None:
        self.assertEqual(set(self.declaration), {"version", "skip"})
        self.assertEqual(self.declaration["version"], 1)
        self.assertEqual(self.declaration["skip"], {"paths": ["openspec/**"]})

    def test_no_literal_repository_path_the_tests_read_is_under_a_skip_entry(self) -> None:
        # Sees reads written as `REPOSITORY / "a" / "b/c"`, the form these tests use, joining the segments. It can't
        # see a path built any other way, or read inside called code; the catalogue's reads have their own test.
        entries = self.declaration["skip"]["paths"]
        read: set[str] = set()
        for source in sorted((REPOSITORY / "scripts" / "tests").glob("test_*.py")):
            for chain in re.findall(r'REPOSITORY((?:\s*/\s*"[^"\n]+")+)', source.read_text(encoding="utf-8")):
                read.add("/".join(re.findall(r'"([^"]+)"', chain)))
        self.assertIn("README.md", read)  # so the scan is finding the reads
        self.assertIn("scripts/tests", read)  # and joining segments
        # A directory read counts as under `dir/**` too.
        self.assertEqual(sorted(path for path in read if skipped(path, entries) or skipped(path + "/", entries)), [])

    def test_no_file_the_catalogue_validation_reads_matches_a_skip_entry(self) -> None:
        entries = self.declaration["skip"]["paths"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            skill = "---\nname: {0}\ndescription: D.\n---\n"
            # A file at every skipped path, a skill under each, and a plugin, so whatever the validation reads is here.
            for entry in entries:
                base = entry[:-3] if entry.endswith("/**") else entry
                target = root / base
                if entry.endswith("/**"):
                    (target / "x").mkdir(parents=True)
                    (target / "x" / "SKILL.md").write_text(skill.format("x"))
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("text\n")
            (root / "plugins/p/skills/s").mkdir(parents=True)
            (root / "plugins/p/skills/s/SKILL.md").write_text(skill.format("s"))
            (root / "plugins/p/contract").mkdir()
            (root / "plugins/p/contract/events.json").write_text("{}")
            (root / ".claude-plugin").mkdir()
            manifest = {"name": "troupe-run", "owner": {"name": "o"}, "plugins": [{"name": "p", "source": "./plugins/p"}]}
            (root / ".claude-plugin/marketplace.json").write_text(json.dumps(manifest))
            read = [path.relative_to(root).as_posix() for path in catalogue.inputs(root)]
        self.assertIn("plugins/p/skills/s/SKILL.md", read)
        self.assertIn("plugins/p/contract/events.json", read)
        self.assertEqual([path for path in read if skipped(path, entries)], [])

    def test_no_skip_entry_names_a_directory_holding_this_repositorys_skills(self) -> None:
        entries = self.declaration["skip"]["paths"]
        read = [path.relative_to(REPOSITORY).as_posix() for path in catalogue.inputs(REPOSITORY)]
        self.assertTrue(any(fnmatch(path, ".agents/skills/*/SKILL.md") for path in read))
        self.assertEqual([path for path in read if skipped(path, entries)], [])

    @unittest.skipUnless(GUARD.is_file(), "the guard isn't delivered yet")
    def test_the_guard_skips_an_openspec_only_commit_and_fully_checks_one_with_a_skill_or_the_readme(self) -> None:
        spec = importlib.util.spec_from_file_location("guard", GUARD)
        assert spec is not None and spec.loader is not None
        guard = importlib.util.module_from_spec(spec)
        sys.modules["guard"] = guard
        spec.loader.exec_module(guard)
        declaration = guard.check_paths(CHECK_PATHS.read_text(encoding="utf-8"))
        only_openspec = guard.check_scope(["openspec/changes/x/tasks.md"], declaration)
        self.assertFalse(only_openspec.full)
        self.assertEqual(only_openspec.names, ())
        with_skill = guard.check_scope(["openspec/changes/x/tasks.md", ".agents/skills/x/SKILL.md"], declaration)
        self.assertTrue(with_skill.full)
        self.assertTrue(guard.check_scope(["README.md"], declaration).full)


class QualityGatesConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = tomllib.loads(QUALITY_GATES.read_text(encoding="utf-8"))

    def test_it_declares_complexity_for_python_audit_and_size_and_no_coverage_or_mutation(self) -> None:
        self.assertEqual(self.config["version"], 1)
        self.assertEqual(set(self.config), {"version", "complexity", "audit", "size"})
        self.assertEqual(set(self.config["complexity"]), {"block_above", "languages", "exclude"})
        self.assertEqual(self.config["complexity"]["languages"], ["python"])
        self.assertEqual(set(self.config["audit"]), {"lock_files", "block"})
        self.assertEqual(self.config["audit"]["block"], ["high", "critical"])
        self.assertEqual(set(self.config["size"]), {"block_above", "warn_above", "exclude"})
        self.assertLessEqual(self.config["size"]["warn_above"], self.config["size"]["block_above"])

    @unittest.skipUnless((REPOSITORY / "scripts/quality_gates.py").is_file(), "quality_gates.py isn't delivered yet")
    def test_the_delivered_module_reads_it(self) -> None:
        spec = importlib.util.spec_from_file_location("quality_gates", REPOSITORY / "scripts/quality_gates.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules["quality_gates"] = module
        spec.loader.exec_module(module)
        config = module.read_config(REPOSITORY)
        self.assertIsNone(config.coverage)


if __name__ == "__main__":
    unittest.main()
