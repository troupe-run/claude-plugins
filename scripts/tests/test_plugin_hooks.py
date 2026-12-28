"""Tests for scripts/plugin_hooks.py: a listed plugin's hooks file, and the session-start budget (spec:
catalogue-validation), each on a fixture tree with one fault."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogue  # noqa: E402
import plugin_hooks  # noqa: E402
from test_catalogue import REPOSITORY, Fixture  # noqa: E402

HOOKS = "plugins/coord/hooks/hooks.json"


def session_start(*handlers: dict[str, object], matcher: str | None = None) -> dict[str, object]:
    group: dict[str, object] = {"hooks": list(handlers)}
    if matcher is not None:
        group["matcher"] = matcher
    return {"hooks": {"SessionStart": [group]}}


def command(text: str, **fields: object) -> dict[str, object]:
    return {"type": "command", "command": text, **fields}


class HooksFixture(Fixture):
    """A catalogue listing one plugin, `coord`, which each test gives a hooks file."""

    def setUp(self) -> None:
        super().setUp()
        self.add_plugin("coord")

    def write_hooks(self, data: object) -> None:
        self.write(HOOKS, data if isinstance(data, str) else json.dumps(data))

    def notes(self) -> list[str]:
        _, _, notes = catalogue.validate(self.root)
        return notes


class HooksFileTests(HooksFixture):
    def test_a_plugin_with_no_hooks_file_has_no_hook_problems_or_notes(self) -> None:
        self.assert_only()
        self.assertEqual(self.notes(), [])

    def test_a_misspelt_event_is_reported_with_the_events_listed(self) -> None:
        self.write_hooks({"hooks": {"SessionStarts": [{"hooks": [command("true")]}]}})
        [line] = self.lines()
        self.assertTrue(line.startswith(f"{HOOKS}: hooks.SessionStarts: isn't a hook event; the events are "), line)
        self.assertIn("SessionStart, ", line)

    def test_a_repeated_key_is_reported_rather_than_one_value_kept(self) -> None:
        self.write_hooks('{"hooks": {}, "hooks": {}}')
        self.assert_only(f"{HOOKS}: hooks: appears twice in one of the file's objects. Fix: keep one.")

    def test_an_unknown_top_level_key_is_reported(self) -> None:
        self.write_hooks({"hooks": {}, "matcher": "startup"})
        self.assert_only(
            f"{HOOKS}: matcher: isn't a key this file takes; it takes description, hooks. Fix: correct its "
            "spelling, or, if Claude Code documents it, add it to scripts/plugin_hooks.py."
        )

    def test_an_event_map_without_the_hooks_wrapper_is_reported(self) -> None:
        self.write_hooks({"SessionStart": [{"hooks": [command("true")]}]})
        self.assertEqual(
            self.lines()[-1],
            f"{HOOKS}: hooks: is missing or isn't an object. Fix: map each event to its groups: "
            '{"<event>": [...]}.',
        )

    def test_hooks_that_isnt_an_object_is_reported(self) -> None:
        self.write_hooks({"hooks": []})
        self.assert_only(
            f"{HOOKS}: hooks: is missing or isn't an object. Fix: map each event to its groups: "
            '{"<event>": [...]}.'
        )

    def test_a_group_with_an_empty_hooks_array_is_reported(self) -> None:
        self.write_hooks({"hooks": {"SessionStart": [{"hooks": []}]}})
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks: is missing or isn't a non-empty array. Fix: list the group's "
            "handlers."
        )

    def test_a_group_with_no_hooks_is_reported(self) -> None:
        self.write_hooks({"hooks": {"SessionStart": [{"matcher": "startup"}]}})
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks: is missing or isn't a non-empty array. Fix: list the group's "
            "handlers."
        )

    def test_a_non_string_matcher_is_reported(self) -> None:
        self.write_hooks({"hooks": {"PreToolUse": [{"matcher": 3, "hooks": [command("true")]}]}})
        self.assert_only(
            f"{HOOKS}: hooks.PreToolUse[0].matcher: isn't a string. Fix: make it one, or remove it to match every "
            "case."
        )

    def test_a_command_handler_with_no_command_is_reported_and_not_run(self) -> None:
        self.write_hooks(session_start({"type": "command"}))
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks[0].command: is missing or empty. Fix: give it the command to run."
        )
        self.assertEqual(self.notes(), [])

    def test_an_unknown_handler_type_is_reported(self) -> None:
        self.write_hooks({"hooks": {"Stop": [{"hooks": [{"type": "script", "command": "true"}]}]}})
        self.assert_only(
            f"{HOOKS}: hooks.Stop[0].hooks[0].type: 'script' isn't a handler type; the types are agent, command, "
            "http, mcp_tool, prompt. Fix: give one of them."
        )

    def test_a_list_valued_handler_type_is_reported_rather_than_crashing(self) -> None:
        self.write_hooks({"hooks": {"Stop": [{"hooks": [{"type": ["command"], "command": "true"}]}]}})
        self.assert_only(
            f"{HOOKS}: hooks.Stop[0].hooks[0].type: ['command'] isn't a handler type; the types are agent, "
            "command, http, mcp_tool, prompt. Fix: give one of them."
        )

    def test_an_unknown_handler_field_is_reported(self) -> None:
        self.write_hooks({"hooks": {"Stop": [{"hooks": [command("true", timeoutSeconds=5)]}]}})
        [line] = self.lines()
        self.assertTrue(line.startswith(f"{HOOKS}: hooks.Stop[0].hooks[0].timeoutSeconds: isn't a key "), line)
        self.assertTrue(line.endswith("add it to scripts/plugin_hooks.py."), line)

    def test_an_unknown_group_field_names_plugin_hooks_as_where_to_add_it(self) -> None:
        self.write_hooks({"hooks": {"Stop": [{"hooks": [command("true")], "matchers": "x"}]}})
        [line] = self.lines()
        self.assertTrue(line.startswith(f"{HOOKS}: hooks.Stop[0].matchers: isn't a key "), line)
        self.assertTrue(line.endswith("add it to scripts/plugin_hooks.py."), line)

    def test_hooks_of_other_events_are_checked_but_not_run(self) -> None:
        self.write_hooks({"hooks": {"Stop": [{"hooks": [command("exit 3")]}]}})
        self.assert_only()
        self.assertEqual(self.notes(), [])


class UnmeasurableTests(HooksFixture):
    def test_a_prompt_handler_at_session_start_is_refused(self) -> None:
        self.write_hooks(session_start({"type": "prompt", "prompt": "Say hello."}))
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks[0].type: is 'prompt': the check can't run it to measure what it "
            "adds to context. Fix: make session-start hooks command hooks, so their output can be measured."
        )

    def test_an_mcp_tool_handler_at_session_start_is_refused(self) -> None:
        self.write_hooks(session_start({"type": "mcp_tool", "server": "s", "tool": "t"}))
        [line] = self.lines()
        self.assertTrue(line.startswith(f"{HOOKS}: hooks.SessionStart[0].hooks[0].type: is 'mcp_tool': "), line)

    def test_a_powershell_command_at_session_start_is_refused(self) -> None:
        self.write_hooks(session_start(command("Write-Output hi", shell="powershell")))
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks[0].shell: is powershell, which the check can't run to measure "
            "what the hook adds to context. Fix: remove it, to run the hook in the default shell."
        )

    def test_a_shell_that_isnt_bash_or_powershell_is_reported(self) -> None:
        self.write_hooks(session_start(command("true", shell="zsh")))
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks[0].shell: 'zsh' isn't a shell. Fix: use bash or powershell."
        )


class BudgetTests(HooksFixture):
    def test_9000_characters_passes_and_notes_the_size_and_what_is_left(self) -> None:
        self.write_hooks(session_start(command("printf '%9000s' ''")))
        self.assert_only()
        self.assertEqual(
            self.notes(),
            [f"{HOOKS}: hooks.SessionStart[0].hooks[0]: prints 9000 characters, 0 left of the 9000 budget"],
        )

    def test_9001_characters_fails_naming_the_hook_its_size_and_the_budget(self) -> None:
        self.write_hooks(session_start(command("printf '%9001s' ''")))
        self.assert_only(
            f"{HOOKS}: hooks.SessionStart[0].hooks[0]: prints 9001 characters, over the 9000-character budget for "
            "session-start output. Fix: shorten what it prints."
        )

    def test_characters_not_bytes_are_counted(self) -> None:
        self.write_hooks(session_start(command("printf 'é%.0s' $(seq 9000)")))
        self.assert_only()
        self.assertIn("prints 9000 characters", self.notes()[0])

    def test_a_hook_exiting_3_fails_naming_the_code(self) -> None:
        self.write_hooks(session_start(command("echo hi; exit 3")))
        self.assert_only(f"{HOOKS}: hooks.SessionStart[0].hooks[0]: exits 3. Fix: fix the hook so it runs and exits 0.")

    def test_a_hook_that_hangs_fails_after_the_timeout(self) -> None:
        self.write_hooks(session_start(command("sleep 5")))
        with mock.patch.object(plugin_hooks, "TIMEOUT", 0.2):
            self.assert_only(
                f"{HOOKS}: hooks.SessionStart[0].hooks[0]: didn't finish within 0.2 seconds. Fix: fix the hook so "
                "it runs and exits 0."
            )

    def test_the_shell_form_sees_the_plugin_root_and_runs_from_the_repository_root(self) -> None:
        self.write("plugins/coord/rules/a.md", "abc")
        self.write("marker", "")
        self.write_hooks(session_start(command('test -f marker && cat "${CLAUDE_PLUGIN_ROOT}/rules/a.md"')))
        self.assert_only()
        self.assertIn("prints 3 characters", self.notes()[0])

    def test_the_exec_form_runs_without_a_shell_with_the_plugin_root_replaced(self) -> None:
        self.write("plugins/coord/rules/a.md", "abcd")
        self.write_hooks(session_start(command("cat", args=["${CLAUDE_PLUGIN_ROOT}/rules/a.md"])))
        self.assert_only()
        self.assertIn("prints 4 characters", self.notes()[0])

    def test_the_notes_are_printed_before_the_summary(self) -> None:
        self.write_hooks(session_start(command("printf abc")))
        with redirect_stdout(io.StringIO()) as out:
            code = catalogue.main(["--root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(
            out.getvalue().splitlines(),
            [
                f"{HOOKS}: hooks.SessionStart[0].hooks[0]: prints 3 characters, 8997 left of the 9000 budget",
                "catalogue: the manifest and 0 skills are valid",
            ],
        )


PLUGIN = REPOSITORY / "plugins" / "troupe-rules"
RULES = PLUGIN / "rules"
PLUGIN_FILES = [
    ".claude-plugin/plugin.json",
    "README.md",
    "hooks/hooks.json",
    "rules/add-issues-to-the-roadmap.md",
    "rules/dont-remove-the-worktree-youre-in.md",
    "rules/guard-refusal-other-routes.md",
    "rules/keep-issues-and-the-board-in-sync.md",
]
RELEASE_CHANGELOG = "CHANGELOG.md"
"""The file release-please writes at the plugin's root on each release (the catalogue's CHANGELOG)."""
RULE_FILES = [
    "add-issues-to-the-roadmap.md",
    "dont-remove-the-worktree-youre-in.md",
    "guard-refusal-other-routes.md",
    "keep-issues-and-the-board-in-sync.md",
]


def the_hook() -> str:
    data = json.loads((PLUGIN / plugin_hooks.HOOKS_FILE).read_text(encoding="utf-8"))
    return data["hooks"]["SessionStart"][0]["hooks"][0]["command"]


def tree(directory: Path) -> dict[str, tuple[int, bytes]]:
    """Every file and directory under directory, with its modification time and content."""
    found: dict[str, tuple[int, bytes]] = {}
    for path in sorted(directory.rglob("*")):
        content = path.read_bytes() if path.is_file() else b""
        found[path.relative_to(directory).as_posix()] = (path.stat().st_mtime_ns, content)
    return found


class TroupeRulesTests(unittest.TestCase):
    """The published troupe-rules plugin (spec: session-rules). The hook only ever runs against a copy of the plugin
    in a temporary directory, with HOME another empty one, so a hook that writes can't touch the repository or the
    real home directory."""

    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.copy = Path(scratch.name).resolve() / "plugin"
        shutil.copytree(PLUGIN, self.copy)
        self.home = Path(scratch.name).resolve() / "home"
        self.home.mkdir()
        patch = mock.patch.dict(os.environ, {"HOME": str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_plugin_holds_exactly_its_manifest_readme_hook_and_rules_and_maybe_a_release_changelog(self) -> None:
        found = sorted(path.relative_to(PLUGIN).as_posix() for path in PLUGIN.rglob("*") if path.is_file())
        self.assertEqual([name for name in found if name != RELEASE_CHANGELOG], PLUGIN_FILES)

    def test_the_rules_directory_holds_the_four_rules_and_nothing_else(self) -> None:
        self.assertEqual(sorted(path.name for path in RULES.iterdir()), RULE_FILES)

    def test_the_hooks_file_registers_one_session_start_command_with_no_matcher(self) -> None:
        data = json.loads((PLUGIN / plugin_hooks.HOOKS_FILE).read_text(encoding="utf-8"))
        self.assertEqual(list(data["hooks"]), ["SessionStart"])
        [group] = data["hooks"]["SessionStart"]
        self.assertEqual(list(group), ["hooks"])
        [handler] = group["hooks"]
        self.assertEqual(sorted(handler), ["command", "type"])
        self.assertEqual(handler["type"], "command")

    def test_the_hook_prints_each_rule_file_in_name_order_followed_by_a_blank_line(self) -> None:
        printed, failure = plugin_hooks.run(self.copy, self.copy, the_hook(), None)
        self.assertEqual(failure, "")
        expected = "".join((RULES / name).read_text(encoding="utf-8") + "\n" for name in RULE_FILES)
        self.assertEqual(printed, expected)

    def test_each_rule_file_ends_in_a_newline_so_the_blank_line_separates_rules(self) -> None:
        for name in RULE_FILES:
            with self.subTest(name):
                self.assertTrue((RULES / name).read_text(encoding="utf-8").endswith("\n"))

    def test_no_rule_links_to_a_markdown_file(self) -> None:
        for name in RULE_FILES:
            with self.subTest(name):
                self.assertIsNone(re.search(r"\]\([^)]*\.md\)", (RULES / name).read_text(encoding="utf-8")))

    def test_no_rule_holds_a_home_directory_path(self) -> None:
        for name in RULE_FILES:
            with self.subTest(name):
                self.assertIsNone(re.search(r"~/|/Users/|/home/", (RULES / name).read_text(encoding="utf-8")))

    def test_the_hook_creates_changes_and_removes_no_file_in_the_plugin_or_home(self) -> None:
        before = (tree(self.copy), tree(self.home))
        printed, failure = plugin_hooks.run(self.copy, self.copy, the_hook(), None)
        self.assertEqual(failure, "")
        self.assertTrue(printed)
        self.assertEqual((tree(self.copy), tree(self.home)), before)
