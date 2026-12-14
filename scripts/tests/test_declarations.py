"""Tests for the repository's own declarations, which the delivered guard and quality gates read:
scripts/check-paths.toml (design D9) and quality-gates.toml (design D8)."""

from __future__ import annotations

import importlib.util
import sys
import tomllib
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent.parent
CHECK_PATHS = REPOSITORY / "scripts" / "check-paths.toml"
QUALITY_GATES = REPOSITORY / "quality-gates.toml"
GUARD = REPOSITORY / "scripts" / "guard.py"


class CheckPathsTests(unittest.TestCase):
    """Every commit runs the full check: the OpenSpec gate reads openspec/, so no path is left that no gate reads
    (check-pinned-openspec design D7). If a skip group comes back, so must tests that nothing a gate reads is under it
    (this file's history before that change has them)."""

    def test_it_declares_version_1_and_nothing_else_no_skip_and_no_scopes(self) -> None:
        self.assertEqual(tomllib.loads(CHECK_PATHS.read_text(encoding="utf-8")), {"version": 1})

    @unittest.skipUnless(GUARD.is_file(), "the guard isn't delivered yet")
    def test_the_guard_gives_an_openspec_only_commit_a_skill_commit_and_a_readme_commit_the_full_check(self) -> None:
        spec = importlib.util.spec_from_file_location("guard", GUARD)
        assert spec is not None and spec.loader is not None
        guard = importlib.util.module_from_spec(spec)
        sys.modules["guard"] = guard
        spec.loader.exec_module(guard)
        declaration = guard.check_paths(CHECK_PATHS.read_text(encoding="utf-8"))
        for staged in (["openspec/changes/x/tasks.md"], [".agents/skills/x/SKILL.md"], ["README.md"]):
            with self.subTest(staged=staged):
                scope = guard.check_scope(staged, declaration)
                self.assertTrue(scope.full)
                self.assertEqual(scope.names, ())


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
