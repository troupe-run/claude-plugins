# /// script
# requires-python = ">=3.14"
# dependencies = ["lizard==1.26.1", "pyyaml==6.0.3"]
# ///
"""Run every quality gate, in order, stopping at the first failure.

Usage: uv run scripts/check.py [--base REV]
       uv run scripts/check.py --delivery

The same script runs locally, in the guard's commit hook and in CI's `check` job, so they can't
diverge (spec: quality-check). The development-workflow guard, delivered from
troupe-run/infrastructure, runs it before every commit and quotes its `check: <gate> failed` line.
uv installs its two packages for the script itself: PyYAML, which the catalogue validation reads
frontmatter with, and lizard, which the delivered complexity gate runs.

The gates are the check's own tests and the catalogue validation (scripts/catalogue.py), plus,
once troupe-run/infrastructure has delivered scripts/quality_gates.py, the complexity and size of
what the work adds or edits since --base (or since it left origin/main), and on CI's leg
(QUALITY_GATES_LEG=true) the dependency audit. Every local run also validates OpenSpec strictly
with the version .github/workflows/guard.yml pins as OPENSPEC_VERSION, from an `openspec` on PATH at
that version or npx, and refuses when it can't have that version; on GitHub Actions it leaves that
to the guard job (spec: openspec-gate; check-pinned-openspec design D6). So it needs Node (npx) or
the pinned OpenSpec on PATH. Coverage and mutation testing are off here (owner,
2026-12-06): the marketplace holds JSON and Markdown.

With --delivery, it runs what troupe-run/infrastructure runs on this repository's main with a
delivery written over it: the check's own tests. It measures nothing against a base and leaves the
git hooks alone (infrastructure spec: guard-delivery).
"""

import argparse
import importlib.util
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

Gate = tuple[str, list[str]]

LEG = "QUALITY_GATES_LEG"
"""Set to `true` by CI's check job, under GitHub Actions only, to run the dependency audit."""

QUALITY_GATES = Path("scripts") / "quality_gates.py"
CATALOGUE = Path("scripts") / "catalogue.py"
GUARD = Path("scripts") / "guard.py"
OPENSPEC_GATE = Path("scripts") / "openspec_pinned.py"
"""OpenSpec's strict validation at the version the guard pins on GitHub, read from guard.yml, so a
change the guard would refuse is refused here first (spec: openspec-gate)."""

NOT_DELIVERED = (
    "scripts/quality_gates.py isn't delivered yet, so complexity, size and audit don't run "
    "(troupe-run/infrastructure delivers it with the guard)"
)


def on_leg(env: Mapping[str, str]) -> bool:
    """Whether this run is CI's audit leg. Set anywhere else, or to anything but `true`, the
    variable stops the check: the audit needs the network and runs in CI only."""
    value = env.get(LEG, "")
    if value == "":
        return False
    if value != "true":
        sys.exit(f"check: {LEG}={value!r} isn't valid. Fix: unset it; CI's check job sets it to true.")
    if env.get("GITHUB_ACTIONS") != "true":
        sys.exit(
            f"check: {LEG} is set, but this isn't GitHub Actions. The dependency audit runs in "
            f"CI's check job only. Fix: unset {LEG}."
        )
    return True


def script_tests() -> Gate:
    """The check's own tests: every test under scripts/tests/, found by discovery, so a new one
    needs no list. The first gate of every run, and the whole of a delivery's."""
    return ("check.py tests", [sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests"])


def gates(root: Path, env: Mapping[str, str], base: str | None = None) -> tuple[list[Gate], str | None]:
    """The gates in order (design D7), and a notice when the delivered ones can't run yet."""
    leg = on_leg(env)
    catalogue = ("catalogue", [sys.executable, str(root / CATALOGUE)])
    openspec = ("openspec strict", [sys.executable, str(root / OPENSPEC_GATE)])
    if not (root / QUALITY_GATES).is_file():
        return [script_tests(), catalogue, openspec], NOT_DELIVERED
    measures = str(root / QUALITY_GATES)
    on_base = ["--base", base] if base else []
    audit = [("audit", [sys.executable, measures, "audit", *on_base])] if leg else []
    return [
        script_tests(),
        # Complexity and size need only git and lizard, so they run before the validation.
        ("complexity", [sys.executable, measures, "complexity", *on_base]),
        ("size", [sys.executable, measures, "size", *on_base]),
        catalogue,
        openspec,
        *audit,
    ], None


def activate_git_hooks(root: Path) -> str | None:
    """Turn the repository's git hooks on through the guard, once the guard is here (design D11).

    Git never runs hooks from a fresh clone, so the project's own tooling turns them on. The logic
    lives in scripts/guard.py, which troupe-run/infrastructure delivers; until it arrives, there are
    no hooks to turn on.
    """
    guard_py = root / GUARD
    if not guard_py.exists() or not (root / ".git").exists():
        return None  # no guard yet, or not a git checkout (for example, an unpacked archive)
    spec = importlib.util.spec_from_file_location("guard", guard_py)
    assert spec is not None and spec.loader is not None
    guard = importlib.util.module_from_spec(spec)
    # Registered before it runs: the guard's dataclasses look their module up while it loads.
    sys.modules["guard"] = guard
    spec.loader.exec_module(guard)
    notice: str | None = guard.activate_hooks(root)
    return notice


def run_gates(steps: Sequence[Gate], cwd: Path) -> int:
    for label, command in steps:
        print(f"==> {label}", flush=True)
        started = time.monotonic()
        result = subprocess.run(command, cwd=cwd, check=False)
        elapsed = time.monotonic() - started
        if result.returncode != 0:
            code = result.returncode
            print(f"check: {label} failed (exit {code}) after {elapsed:.1f}s", flush=True)
            return code
        print(f"    {label} passed in {elapsed:.1f}s", flush=True)
    print("check: all gates passed", flush=True)
    return 0


def main(
    argv: Sequence[str] | None = None,
    root: Path = ROOT,
    env: Mapping[str, str] = os.environ,
    run: Callable[[Sequence[Gate], Path], int] = run_gates,
) -> int:
    # --base for the quality gates, and --delivery; this repository declares no scopes, so the
    # guard never passes --scope, and argparse refuses it.
    # No abbreviations: `--deliv` isn't `--delivery`, it's an argument the check doesn't take.
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0], allow_abbrev=False)
    parser.add_argument("--base", help="the commit the complexity, size and audit gates compare with")
    parser.add_argument(
        "--delivery",
        action="store_true",
        help="the checks for a delivery from troupe-run/infrastructure, written over main",
    )
    args = parser.parse_args(argv)
    if args.base == "":
        sys.exit("check: --base is empty. Fix: name a commit, or leave --base out to compare with origin/main.")
    # A malformed QUALITY_GATES_LEG stops every run, --delivery's too, before any gate.
    on_leg(env)
    if args.delivery:
        if args.base is not None:
            sys.exit(
                "check: --delivery measures nothing against a base, so it takes no --base. "
                "Fix: run `uv run scripts/check.py --delivery` alone."
            )
        # No audit, whatever the leg says: a delivery measures nothing. No hooks: they write git config.
        return run([script_tests()], root)
    steps, notice = gates(root, env, args.base)
    if notice is not None:
        print(f"check: {notice}", flush=True)
    activated = activate_git_hooks(root)
    if activated is not None:
        print(f"check: {activated}", flush=True)
    return run(steps, root)


if __name__ == "__main__":
    sys.exit(main())
