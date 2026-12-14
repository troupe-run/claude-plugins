"""Tests for scripts/check.py: one per quality-check scenario. Gates are injected, so no test runs the full check."""

from __future__ import annotations

import io
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Sequence
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check  # noqa: E402

STAND_IN_GUARD = """
from pathlib import Path

def activate_hooks(root):
    (Path(root) / "activated").write_text("yes")
    return "turned the git hooks on (stand-in)"
"""


class Recorder:
    """Stands in for run_gates: records the gates it's given and passes."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, steps: Sequence[check.Gate], cwd: Path) -> int:
        self.calls.append([label for label, _ in steps])
        return 0


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name).resolve()
        (self.root / "scripts").mkdir()
        self.run_gates = Recorder()

    def tearDown(self) -> None:
        self._directory.cleanup()

    def deliver_quality_gates(self) -> None:
        (self.root / "scripts/quality_gates.py").write_text("# stand-in\n")

    def deliver_guard(self) -> None:
        (self.root / "scripts/guard.py").write_text(STAND_IN_GUARD)

    def main(self, *argv: str, env: dict[str, str] | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = check.main(list(argv), root=self.root, env=env or {}, run=self.run_gates)
        return code, out.getvalue()

    def refused(self, *argv: str, env: dict[str, str] | None = None) -> str:
        """The message the check exits with, after asserting it exited non-zero and ran no gate."""
        err = io.StringIO()
        with redirect_stderr(err), self.assertRaises(SystemExit) as raised:
            self.main(*argv, env=env)
        self.assertNotIn(raised.exception.code, (0, None))
        self.assertEqual(self.run_gates.calls, [])
        return str(raised.exception.code) if isinstance(raised.exception.code, str) else err.getvalue()


class GateOrderTests(Fixture):
    def test_before_the_delivery_the_tests_catalogue_and_openspec_run_and_a_line_says_the_rest_dont(self) -> None:
        code, out = self.main()
        self.assertEqual(code, 0)
        self.assertEqual(self.run_gates.calls, [["check.py tests", "catalogue", "openspec strict"]])
        self.assertIn(f"check: {check.NOT_DELIVERED}", out)

    def test_after_the_delivery_complexity_and_size_run_before_the_catalogue_and_openspec_and_no_audit_off_the_leg(
        self,
    ) -> None:
        self.deliver_quality_gates()
        code, out = self.main()
        self.assertEqual(code, 0)
        self.assertEqual(
            self.run_gates.calls, [["check.py tests", "complexity", "size", "catalogue", "openspec strict"]]
        )
        self.assertNotIn("isn't delivered", out)

    def test_cis_leg_runs_the_audit_after_the_openspec_gate(self) -> None:
        self.deliver_quality_gates()
        self.main(env={"QUALITY_GATES_LEG": "true", "GITHUB_ACTIONS": "true"})
        self.assertEqual(
            self.run_gates.calls,
            [["check.py tests", "complexity", "size", "catalogue", "openspec strict", "audit"]],
        )

    def test_the_openspec_gate_runs_this_checkouts_openspec_pinned_script_with_no_arguments(self) -> None:
        for delivered in (False, True):
            with self.subTest(delivered=delivered):
                if delivered:
                    self.deliver_quality_gates()
                steps, _ = check.gates(self.root, {})
                commands = [command for label, command in steps if label == "openspec strict"]
                self.assertEqual(commands, [[sys.executable, str(self.root / "scripts/openspec_pinned.py")]])

    def test_base_is_passed_to_each_delivered_gate(self) -> None:
        self.deliver_quality_gates()
        steps, _ = check.gates(self.root, {"QUALITY_GATES_LEG": "true", "GITHUB_ACTIONS": "true"}, "abc123")
        delivered = [command for label, command in steps if label in ("complexity", "size", "audit")]
        self.assertEqual(len(delivered), 3)
        for command in delivered:
            self.assertEqual(command[-2:], ["--base", "abc123"])

    def test_every_gate_runs_on_the_checks_own_interpreter(self) -> None:
        self.deliver_quality_gates()
        steps, _ = check.gates(self.root, {"QUALITY_GATES_LEG": "true", "GITHUB_ACTIONS": "true"})
        self.assertTrue(all(command[0] == sys.executable for _, command in steps))

    def test_the_inline_metadata_names_only_pyyaml_and_lizard(self) -> None:
        text = Path(check.__file__).read_text(encoding="utf-8")
        self.assertIn('# dependencies = ["lizard==1.26.1", "pyyaml==6.0.3"]', text)


class FailureTests(Fixture):
    def test_a_failing_gate_stops_the_run_and_its_line_is_last_with_its_exit_code(self) -> None:
        marker = self.root / "later-gate-ran"
        steps: list[check.Gate] = [
            ("check.py tests", [sys.executable, "-c", "raise SystemExit(3)"]),
            ("catalogue", [sys.executable, "-c", f"open({str(marker)!r}, 'w')"]),
        ]
        out = io.StringIO()
        with redirect_stdout(out):
            code = check.run_gates(steps, self.root)
        self.assertEqual(code, 3)
        self.assertFalse(marker.exists())
        last = out.getvalue().splitlines()[-1]
        self.assertTrue(last.startswith("check: check.py tests failed (exit 3) after "), last)

    def test_passing_gates_are_each_reported_with_their_time(self) -> None:
        steps: list[check.Gate] = [("one", [sys.executable, "-c", "pass"]), ("two", [sys.executable, "-c", "pass"])]
        out = io.StringIO()
        with redirect_stdout(out):
            code = check.run_gates(steps, self.root)
        lines = out.getvalue().splitlines()
        self.assertEqual(code, 0)
        self.assertRegex(lines[1], r"^    one passed in \d+\.\ds$")
        self.assertRegex(lines[3], r"^    two passed in \d+\.\ds$")
        self.assertEqual(lines[-1], "check: all gates passed")


class ArgumentTests(Fixture):
    def test_scope_is_refused_with_a_usage_error_before_any_gate(self) -> None:
        message = self.refused("--scope", "docs")
        self.assertIn("unrecognized arguments: --scope docs", message)

    def test_delivery_with_base_is_refused_before_any_gate(self) -> None:
        message = self.refused("--delivery", "--base", "main")
        self.assertIn("--delivery measures nothing against a base, so it takes no --base", message)

    def test_a_leg_variable_other_than_true_is_refused_naming_it_and_its_value(self) -> None:
        message = self.refused(env={"QUALITY_GATES_LEG": "yes", "GITHUB_ACTIONS": "true"})
        self.assertEqual(message, "check: QUALITY_GATES_LEG='yes' isn't valid. Fix: unset it; CI's check job sets it to true.")

    def test_the_leg_variable_outside_github_actions_is_refused(self) -> None:
        message = self.refused(env={"QUALITY_GATES_LEG": "true"})
        self.assertIn("this isn't GitHub Actions", message)
        self.assertIn("Fix: unset QUALITY_GATES_LEG", message)

    def test_a_malformed_leg_variable_stops_delivery_too(self) -> None:
        message = self.refused("--delivery", env={"QUALITY_GATES_LEG": "yes"})
        self.assertIn("QUALITY_GATES_LEG='yes' isn't valid", message)

    def test_abbreviations_of_its_options_are_refused(self) -> None:
        for argv in (["--deliv"], ["--del"], ["--ba", "main"]):
            with self.subTest(argv=argv):
                self.assertIn("unrecognized arguments", self.refused(*argv))

    def test_an_empty_base_is_refused_not_read_as_no_base(self) -> None:
        self.assertIn("--base is empty", self.refused("--base", ""))


class DeliveryTests(Fixture):
    def test_delivery_runs_only_the_checks_own_tests_and_leaves_git_alone(self) -> None:
        self.deliver_quality_gates()
        self.deliver_guard()
        (self.root / ".git").mkdir()
        code, out = self.main("--delivery", env={"QUALITY_GATES_LEG": "true", "GITHUB_ACTIONS": "true"})
        self.assertEqual(code, 0)
        self.assertEqual(self.run_gates.calls, [["check.py tests"]])
        self.assertFalse((self.root / "activated").exists())
        self.assertEqual(out, "")

    def test_delivery_returns_the_tests_exit_code(self) -> None:
        def failing(steps: Sequence[check.Gate], cwd: Path) -> int:
            return 5

        with redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(["--delivery"], root=self.root, env={}, run=failing), 5)


class HookActivationTests(Fixture):
    def git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, check=False)

    def test_before_the_guard_is_delivered_core_hooks_path_is_unchanged_and_every_gate_runs(self) -> None:
        self.git("init", "-q")
        code, _ = self.main()
        self.assertEqual(code, 0)
        self.assertEqual(self.git("config", "--get", "core.hooksPath").stdout, "")
        self.assertEqual(self.run_gates.calls, [["check.py tests", "catalogue", "openspec strict"]])

    def test_after_the_guard_is_delivered_its_activation_runs_and_its_notice_is_printed(self) -> None:
        self.git("init", "-q")
        self.deliver_guard()
        code, out = self.main()
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "activated").exists())
        self.assertIn("check: turned the git hooks on (stand-in)", out.splitlines())
        self.assertEqual(self.run_gates.calls, [["check.py tests", "catalogue", "openspec strict"]])

    def test_a_worktrees_git_file_counts_as_a_checkout(self) -> None:
        (self.root / ".git").write_text("gitdir: elsewhere\n")
        self.deliver_guard()
        self.main()
        self.assertTrue((self.root / "activated").exists())

    def test_not_a_git_checkout_the_activation_isnt_called_and_every_gate_runs(self) -> None:
        self.deliver_guard()
        code, _ = self.main()
        self.assertEqual(code, 0)
        self.assertFalse((self.root / "activated").exists())
        self.assertEqual(self.run_gates.calls, [["check.py tests", "catalogue", "openspec strict"]])


if __name__ == "__main__":
    unittest.main()
