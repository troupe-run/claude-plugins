"""Tests for scripts/openspec_pinned.py: the openspec strict gate validates with exactly guard.yml's
pin, or refuses naming the pin and the fix (spec: openspec-gate; check-pinned-openspec design D1-D6).

Ported from troupe-run/troupe's tests of the same script. Stand-in `which` and `run` keep every test
in its process, and the real scripts/guard.py judges the reports; the real OpenSpec is exercised by
hand (task 4.1)."""

from __future__ import annotations

import io
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))

import guard  # noqa: E402
import openspec_pinned  # noqa: E402

PIN = "2.0.0"
LOCAL = "/bin/openspec"
NPX = "/bin/npx"
NPX_COMMAND = (NPX, "--yes", "--prefer-offline", f"@fission-ai/openspec@{PIN}")
VALIDATE = (*openspec_pinned.VALIDATE,)


def guard_yml(root: Path, *pin_lines: str) -> None:
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    body = "\n".join(["name: guard", "jobs:", "  guard:", "    env:", *pin_lines, ""])
    (workflows / "guard.yml").write_text(body, encoding="utf-8")


def report(*items: tuple[str, str, bool, list[dict[str, str]]]) -> str:
    entries = [{"id": name, "type": kind, "valid": valid, "issues": issues} for kind, name, valid, issues in items]
    return json.dumps({"items": entries})


VALID = report(("spec", "runs", True, []), ("change", "a-change", True, []))
TOO_LONG_MESSAGE = "Requirement text is too long (max 500 characters)"
TOO_LONG = report(
    ("spec", "runs", True, []),
    (
        "change",
        "a-change",
        False,
        [{"level": "ERROR", "path": "runs/spec.md", "message": TOO_LONG_MESSAGE}],
    ),
)


class Stand:
    """Stand-in executables: what's on PATH, and what each command prints."""

    def __init__(self, on_path: dict[str, str], answers: dict[tuple[str, ...], object]) -> None:
        self.on_path = on_path
        self.answers = answers
        self.calls: list[tuple[tuple[str, ...], float]] = []

    def which(self, name: str) -> str | None:
        return self.on_path.get(name)

    def run(self, command: Sequence[str], cwd: Path, timeout: float) -> subprocess.CompletedProcess[str]:
        key = tuple(command)
        self.calls.append((key, timeout))
        answer = self.answers[key]
        if isinstance(answer, BaseException):
            raise answer
        assert isinstance(answer, tuple)
        status, stdout, stderr = answer
        return subprocess.CompletedProcess(list(command), status, stdout, stderr)

    def validated(self) -> bool:
        return any(key[-len(VALIDATE) :] == VALIDATE for key, _ in self.calls)


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name).resolve()

    def tearDown(self) -> None:
        self._directory.cleanup()

    def pinned(self) -> Path:
        """A root whose guard.yml pins PIN, with an openspec/ tree."""
        guard_yml(self.root, f"      OPENSPEC_VERSION: {PIN}")
        (self.root / "openspec").mkdir()
        return self.root

    def gate(self, stand: Stand, env: dict[str, str] | None = None) -> tuple[int, str]:
        out = io.StringIO()
        code = openspec_pinned.main(self.root, env or {}, stand.which, stand.run, out)
        return code, out.getvalue()

    def guard_says(self, stand: Stand) -> tuple[guard.Decision, list[str]]:
        """What the delivered guard says about the root when run as the gate runs it: the whole tree, through
        the pinned runner, over a fresh stand-in with the same answers so the gate's own calls stay apart. A
        test expects this in the gate's output rather than typing the guard's wording (delivered-wording-tests
        design D1)."""
        again = Stand(stand.on_path, stand.answers)
        notes: list[str] = []
        runner = openspec_pinned.pinned_runner(PIN, again.which, again.run)
        decision = guard.openspec_strict(self.root, guard.OpenSpecScope(everything=True), runner, notes)
        return decision, notes

    def assert_gate_prints(self, out: str, decision: guard.Decision, notes: list[str]) -> None:
        """The gate printed each of the guard's notes, and its refusal when it refused."""
        for note in notes:
            self.assertIn(note, out)
        if decision.refused:
            self.assertIn(decision.text(), out)

    def assert_refused_by_openspec_strict(self, decision: guard.Decision) -> None:
        self.assertTrue(decision.refused)
        self.assertEqual(decision.rule, guard.OPENSPEC_RULE)

    def refused_pin(self) -> str:
        with self.assertRaises(openspec_pinned.PinError) as refused:
            openspec_pinned.read_pin(self.root)
        return str(refused.exception)


class PinTests(Fixture):
    """Reading the pin (design D3)."""

    def test_the_pin_is_read_plain_quoted_or_commented(self) -> None:
        lines = {
            "plain": "      OPENSPEC_VERSION: 2.0.0",
            "double-quoted": '      OPENSPEC_VERSION: "2.0.0"',
            "single-quoted": "      OPENSPEC_VERSION: '2.0.0'",
            "commented": "      OPENSPEC_VERSION: 2.0.0 # moved by pull request",
        }
        for name, line in lines.items():
            with self.subTest(name):
                guard_yml(self.root, line)
                self.assertEqual(openspec_pinned.read_pin(self.root), "2.0.0")

    def test_the_pin_file_is_the_guards_own_constant(self) -> None:
        self.assertEqual(guard.OPENSPEC_PIN, ".github/workflows/guard.yml")

    def test_a_missing_guard_yml_is_refused_naming_the_file_and_its_source(self) -> None:
        refused = self.refused_pin()
        self.assertIn(".github/workflows/guard.yml doesn't exist", refused)
        self.assertIn("troupe-run/infrastructure", refused)

    def test_a_malformed_pin_is_refused_naming_what_was_found(self) -> None:
        cases: dict[str, tuple[tuple[str, ...], str]] = {
            "none": ((), "sets it 0 times (none)"),
            "two": (
                ("      OPENSPEC_VERSION: 2.0.0", "      OPENSPEC_VERSION: 2.1.0"),
                "sets it 2 times ('2.0.0', '2.1.0')",
            ),
            "range": (("      OPENSPEC_VERSION: ^2.0.0",), "'^2.0.0', which isn't an exact version"),
            "tag": (("      OPENSPEC_VERSION: latest",), "'latest', which isn't an exact version"),
            "empty": (("      OPENSPEC_VERSION:",), "'', which isn't an exact version"),
            "partial": (("      OPENSPEC_VERSION: 2.0",), "'2.0', which isn't an exact version"),
        }
        for name, (lines, said) in cases.items():
            with self.subTest(name):
                guard_yml(self.root, *lines)
                refused = self.refused_pin()
                self.assertIn(".github/workflows/guard.yml", refused)
                self.assertIn(said, refused)
                self.assertIn("troupe-run/infrastructure", refused)

    def test_any_exact_version_is_read_back_as_written(self) -> None:
        # troupe draws these with hypothesis; the check here needs no package beyond its inline metadata,
        # so a seeded sample stands in.
        sample = random.Random(8)
        versions = ["0.0.0", "999.999.999"] + [
            ".".join(str(sample.randint(0, 999)) for _ in range(3)) for _ in range(200)
        ]
        for version in versions:
            with self.subTest(version):
                guard_yml(self.root, f"      OPENSPEC_VERSION: {version}")
                self.assertEqual(openspec_pinned.read_pin(self.root), version)

    def test_a_malformed_pin_fails_the_gate_without_running_anything(self) -> None:
        guard_yml(self.root, "      OPENSPEC_VERSION: ^2.0.0")
        stand = Stand({"npx": NPX}, {})
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("openspec strict: "))
        self.assertIn("'^2.0.0'", out)
        self.assertEqual(stand.calls, [])


class VersionTests(Fixture):
    """Finding the pinned version (design D4, D5)."""

    def setUp(self) -> None:
        super().setUp()
        self.pinned()

    def test_an_openspec_on_path_at_the_pin_runs_the_validation_with_the_guards_limit(self) -> None:
        stand = Stand(
            {"openspec": LOCAL, "npx": NPX},
            {(LOCAL, "--version"): (0, f"{PIN}\n", ""), (LOCAL, *VALIDATE): (0, VALID, "")},
        )
        code, out = self.gate(stand)
        self.assertEqual(code, 0)
        decision, notes = self.guard_says(stand)
        self.assertFalse(decision.refused)
        self.assertEqual(len(notes), 1)
        self.assertIn(PIN, notes[0])
        fed = len(json.loads(VALID)["items"])
        self.assertEqual(re.findall(r"\d+", notes[0].replace(PIN, "")), [str(fed), str(fed)])  # judged, of
        self.assert_gate_prints(out, decision, notes)
        self.assertTrue(all(key[0] == LOCAL for key, _ in stand.calls))
        self.assertEqual({limit for _, limit in stand.calls}, {guard.OPENSPEC_TIMEOUT_SECONDS})

    def test_an_openspec_on_path_at_another_version_gives_way_to_npx_at_the_pin(self) -> None:
        stand = Stand(
            {"openspec": LOCAL, "npx": NPX},
            {
                (LOCAL, "--version"): (0, "2.4.0\n", ""),
                (*NPX_COMMAND, "--version"): (0, f"{PIN}\n", ""),
                (*NPX_COMMAND, *VALIDATE): (0, VALID, ""),
            },
        )
        code, _ = self.gate(stand)
        self.assertEqual(code, 0)
        validate = [key for key, _ in stand.calls if key[-len(VALIDATE) :] == VALIDATE]
        self.assertEqual(validate, [(*NPX_COMMAND, *VALIDATE)])
        npx_limits = {limit for key, limit in stand.calls if key[0] == NPX}
        self.assertEqual(npx_limits, {openspec_pinned.NPX_TIMEOUT_SECONDS})

    def test_a_requirement_too_long_for_the_pin_fails_the_gate_naming_it_even_when_path_has_a_later_version(
        self,
    ) -> None:
        stand = Stand(
            {"openspec": LOCAL, "npx": NPX},
            {
                (LOCAL, "--version"): (0, "2.3.0\n", ""),
                (*NPX_COMMAND, "--version"): (0, f"{PIN}\n", ""),
                (*NPX_COMMAND, *VALIDATE): (1, TOO_LONG, ""),
            },
        )
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        decision, notes = self.guard_says(stand)
        self.assert_refused_by_openspec_strict(decision)
        self.assert_gate_prints(out, decision, notes)
        for value in ("a-change", "runs/spec.md", TOO_LONG_MESSAGE):
            self.assertIn(value, decision.problem)
        self.assertIn(PIN, decision.fix)

    def test_no_npx_and_no_openspec_at_the_pin_is_refused_naming_both_fixes(self) -> None:
        stand = Stand({"openspec": LOCAL}, {(LOCAL, "--version"): (0, "2.4.0\n", "")})
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        self.assertIn("OpenSpec 2.0.0, the version .github/workflows/guard.yml pins, isn't on PATH", out)
        self.assertIn("(the OpenSpec on PATH reports 2.4.0), and npx isn't either", out)
        self.assertIn("Install Node", out)
        self.assertIn("npm install --global @fission-ai/openspec@2.0.0", out)
        self.assertFalse(stand.validated())

    def test_nothing_on_path_is_refused_the_same_way(self) -> None:
        code, out = self.gate(Stand({}, {}))
        self.assertEqual(code, 1)
        self.assertIn("isn't on PATH, and npx isn't either", out)

    def test_npx_offline_without_the_pin_cached_is_refused_with_its_errors_end_and_the_fix(self) -> None:
        npm_error = "npm error code ENOTCACHED\n" + "x" * 600 + "\nno cached response is available."
        stand = Stand({"npx": NPX}, {(*NPX_COMMAND, "--version"): (1, "", npm_error)})
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        self.assertIn("npx couldn't run OpenSpec 2.0.0", out)
        self.assertIn("it exited 1", out)
        self.assertIn("no cached response is available.", out)
        self.assertNotIn("ENOTCACHED", out)  # only the error's last 500 characters
        self.assertIn("run the check once online so npm caches the pin", out)
        self.assertIn("npm install --global @fission-ai/openspec@2.0.0", out)
        self.assertFalse(stand.validated())

    def test_npx_that_reports_another_version_is_refused_naming_both_and_not_judged(self) -> None:
        stand = Stand({"npx": NPX}, {(*NPX_COMMAND, "--version"): (0, "2.4.0\n", "")})
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        self.assertIn("asked for OpenSpec 2.0.0", out)
        self.assertIn("what ran reports 2.4.0", out)
        self.assertFalse(stand.validated())

    def test_a_broken_openspec_on_path_gives_way_to_npx(self) -> None:
        stand = Stand(
            {"openspec": LOCAL, "npx": NPX},
            {
                (LOCAL, "--version"): (1, "", "boom"),
                (*NPX_COMMAND, "--version"): (0, f"{PIN}\n", ""),
                (*NPX_COMMAND, *VALIDATE): (0, VALID, ""),
            },
        )
        self.assertEqual(self.gate(stand)[0], 0)

    def test_a_validation_that_runs_too_long_fails_naming_the_limit(self) -> None:
        stand = Stand(
            {"npx": NPX},
            {
                (*NPX_COMMAND, "--version"): (0, f"{PIN}\n", ""),
                (*NPX_COMMAND, *VALIDATE): subprocess.TimeoutExpired("npx", 180.0),
            },
        )
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        self.assertIn("ran for more than 180 seconds", out)

    def test_an_unreadable_report_fails_rather_than_passes(self) -> None:
        stand = Stand(
            {"openspec": LOCAL},
            {(LOCAL, "--version"): (0, f"{PIN}\n", ""), (LOCAL, *VALIDATE): (0, "not json", "oops")},
        )
        code, out = self.gate(stand)
        self.assertEqual(code, 1)
        decision, notes = self.guard_says(stand)
        self.assert_refused_by_openspec_strict(decision)
        self.assert_gate_prints(out, decision, notes)
        self.assertIn(PIN, decision.problem)
        self.assertIn("oops", decision.problem)  # the stand-in's error output

    def test_openspec_runs_with_telemetry_off_and_no_token(self) -> None:
        env = openspec_pinned.quiet_env({"PATH": "/bin", "GITHUB_TOKEN": "secret"})
        self.assertEqual(env, {"PATH": "/bin", "OPENSPEC_TELEMETRY": "0", "DO_NOT_TRACK": "1"})


class CiTests(Fixture):
    """On CI (design D6)."""

    def test_on_github_actions_the_gate_says_the_guard_job_validates_and_runs_nothing(self) -> None:
        stand = Stand({}, {})
        code, out = self.gate(stand, {"GITHUB_ACTIONS": "true"})
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), openspec_pinned.CI_NOTE)
        self.assertIn("the guard job validates OpenSpec at the same pin", out)
        self.assertEqual(stand.calls, [])


class MissingGuardTests(Fixture):
    """Without the delivered guard, the gate refuses clearly (design D1)."""

    def test_without_scripts_guard_py_the_gate_fails_naming_it_and_its_source(self) -> None:
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy(SCRIPTS / "openspec_pinned.py", scripts / "openspec_pinned.py")
        self.pinned()
        result = subprocess.run(
            [sys.executable, str(scripts / "openspec_pinned.py")],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr.strip(), openspec_pinned.MISSING_GUARD)
        self.assertIn("scripts/guard.py isn't here", result.stderr)
        self.assertIn("troupe-run/infrastructure", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
