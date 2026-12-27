"""Validate a listed plugin's hooks/hooks.json, and measure what its session-start hooks add to context.

Part of the catalogue validation (scripts/catalogue.py calls check_hooks for each listed plugin; spec:
catalogue-validation, "A listed plugin's hooks file is well formed", "Session-start hook output stays inside the
budget" and "A session-start hook the check can't measure is refused"). It's a module of its own because
catalogue.py is near the size gate (the org-working-rules change, design D3).

The key sets come from Claude Code's hooks reference (code.claude.com/docs/en/hooks), checked 2026-12-28. When a
plugin needs an event, a handler type or a field Claude Code has added, add it here.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Protocol

HOOKS_FILE = Path("hooks") / "hooks.json"

HOOKS_FILE_KEYS = frozenset({"description", "hooks"})
"""A plugin's hooks file: an optional `description` and the `hooks` wrapper around the event map (plugins-reference,
"Hooks": a file with only the event map fails to load)."""

HOOK_EVENTS = frozenset({
    "SessionStart", "Setup", "UserPromptSubmit", "UserPromptExpansion", "PreSkillShellCommand", "PreToolUse",
    "PermissionRequest", "PermissionDenied", "PostToolUse", "PostToolUseFailure", "PostToolBatch", "Notification",
    "MessageDisplay", "SubagentStart", "SubagentStop", "TaskCreated", "TaskCompleted", "Stop", "StopFailure",
    "Interrupt", "TeammateIdle", "InstructionsLoaded", "ConfigChange", "CwdChanged", "DirectoryAdded", "FileChanged",
    "WorktreeCreate", "WorktreeRemove", "PreCompact", "PostCompact", "PreModelSwitch", "PostModelSwitch",
    "Elicitation", "ElicitationResult", "SessionEnd",
})  # fmt: skip
"""Every hook event (hooks reference, "Hook lifecycle")."""

GROUP_KEYS = frozenset({"matcher", "hooks"})
"""A matcher group's fields: the only two the reference shows."""

COMMON_HANDLER_KEYS = frozenset({"type", "if", "timeout", "statusMessage", "once"})
HANDLER_KEYS = {
    "command": frozenset({"command", "args", "async", "asyncRewake", "shell", "onFailure"}),
    "http": frozenset({"url", "headers", "allowedEnvVars", "onFailure"}),
    "mcp_tool": frozenset({"server", "tool", "input", "onFailure"}),
    "prompt": frozenset({"prompt", "model"}),
    "agent": frozenset({"prompt", "model"}),
}
"""Each handler type's own fields, besides the common ones (hooks reference, "Hook handler fields")."""

SHELLS = ("bash", "powershell")

SESSION_START = "SessionStart"
BUDGET = 9_000
"""The most a session-start hook may print (owner, 2026-12-28): Claude Code adds up to 10,000 characters to context,
and over that shows a 2,000-character preview instead, so this keeps a margin (spec: session-rules)."""
TIMEOUT = 60
"""Seconds a session-start hook may take here before it's reported as hanging."""

PLUGIN_ROOT = "${CLAUDE_PLUGIN_ROOT}"
KEYS_IN = "plugin_hooks.py"
"""Where an unknown key's fix line sends the reader: this file, which holds the hooks' key sets."""


class Report(Protocol):
    problems: list[object]
    notes: list[str]

    def add(self, path: str, key: str, what: str, fix: str) -> None: ...

    def unknown_keys(
        self, path: str, where: str, found: Mapping[str, object], known: frozenset[str], keys_in: str = ...
    ) -> None: ...


ReadJson = Callable[[Path, str, Report], object | None]


def check_hooks(root: Path, directory: Path, read_json: ReadJson, report: Report) -> None:
    """The plugin's hooks file, when it has one: its structure, and each session-start hook run and measured.
    read_json is the catalogue's reader, which refuses a repeated key."""
    path = directory / HOOKS_FILE
    if not path.is_file():
        return
    shown = path.relative_to(root.resolve()).as_posix()
    data = read_json(path, shown, report)
    if data is None:
        return
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", 'make it {"hooks": {"<event>": [...]}}')
        return
    report.unknown_keys(shown, "", data, HOOKS_FILE_KEYS, KEYS_IN)
    if "description" in data and not isinstance(data["description"], str):
        report.add(shown, "description", "isn't a string", "make it one, or remove it")
    events = data.get("hooks")
    if not isinstance(events, dict):
        report.add(shown, "hooks", "is missing or isn't an object", 'map each event to its groups: {"<event>": [...]}')
        return
    for event, groups in events.items():
        if event not in HOOK_EVENTS:
            report.add(
                shown,
                f"hooks.{event}",
                f"isn't a hook event; the events are {', '.join(sorted(HOOK_EVENTS))}",
                "correct its spelling, or, if Claude Code documents it, add it to scripts/plugin_hooks.py",
            )
            continue
        for where, handler in _handlers(shown, f"hooks.{event}", groups, report):
            if _check_handler(shown, where, handler, report) and event == SESSION_START:
                _measure(root, directory, shown, where, handler, report)


def _handlers(
    shown: str, where: str, groups: object, report: Report
) -> list[tuple[str, Mapping[str, object]]]:
    """Each handler object in the event's groups, with where it is, after reporting what's wrong with the groups."""
    if not isinstance(groups, list) or not groups:
        report.add(shown, where, "isn't a non-empty array of groups", 'make it [{"hooks": [...]}]')
        return []
    found: list[tuple[str, Mapping[str, object]]] = []
    for index, group in enumerate(groups):
        at = f"{where}[{index}]"
        if not isinstance(group, dict):
            report.add(shown, at, "isn't an object", 'make it {"hooks": [...]}, with a "matcher" if it needs one')
            continue
        report.unknown_keys(shown, f"{at}.", group, GROUP_KEYS, KEYS_IN)
        if "matcher" in group and not isinstance(group["matcher"], str):
            report.add(shown, f"{at}.matcher", "isn't a string", "make it one, or remove it to match every case")
        handlers = group.get("hooks")
        if not isinstance(handlers, list) or not handlers:
            report.add(shown, f"{at}.hooks", "is missing or isn't a non-empty array", "list the group's handlers")
            continue
        for position, handler in enumerate(handlers):
            if isinstance(handler, dict):
                found.append((f"{at}.hooks[{position}]", handler))
            else:
                report.add(shown, f"{at}.hooks[{position}]", "isn't an object", 'make it {"type": "command", ...}')
    return found


def _check_handler(shown: str, where: str, handler: Mapping[str, object], report: Report) -> bool:
    """Whether the handler is a well-formed one, after reporting what isn't."""
    kind = handler.get("type")
    if not isinstance(kind, str) or kind not in HANDLER_KEYS:
        report.add(
            shown,
            f"{where}.type",
            f"{kind!r} isn't a handler type; the types are {', '.join(sorted(HANDLER_KEYS))}",
            "give one of them",
        )
        return False
    before = len(report.problems)
    report.unknown_keys(shown, f"{where}.", handler, COMMON_HANDLER_KEYS | HANDLER_KEYS[kind], KEYS_IN)
    if kind == "command":
        command = handler.get("command")
        if not isinstance(command, str) or not command.strip():
            report.add(shown, f"{where}.command", "is missing or empty", "give it the command to run")
        args = handler.get("args")
        if "args" in handler and not (isinstance(args, list) and all(isinstance(a, str) for a in args)):
            report.add(shown, f"{where}.args", "isn't an array of strings", "make it one, or remove it")
        if "shell" in handler and handler["shell"] not in SHELLS:
            report.add(shown, f"{where}.shell", f"{handler['shell']!r} isn't a shell", f"use {' or '.join(SHELLS)}")
    return len(report.problems) == before


def _measure(
    root: Path, directory: Path, shown: str, where: str, handler: Mapping[str, object], report: Report
) -> None:
    """Run a session-start handler as Claude Code would, and report it when it fails or prints over the budget."""
    if handler["type"] != "command":
        report.add(
            shown,
            f"{where}.type",
            f"is {handler['type']!r}: the check can't run it to measure what it adds to context",
            "make session-start hooks command hooks, so their output can be measured",
        )
        return
    if handler.get("shell") == "powershell":
        report.add(
            shown,
            f"{where}.shell",
            "is powershell, which the check can't run to measure what the hook adds to context",
            "remove it, to run the hook in the default shell",
        )
        return
    args = handler.get("args")
    printed, failure = run(root, directory, str(handler["command"]), args if isinstance(args, list) else None)
    if printed is None:
        report.add(shown, where, failure, "fix the hook so it runs and exits 0")
        return
    size = len(printed)
    if size > BUDGET:
        report.add(
            shown,
            where,
            f"prints {size} characters, over the {BUDGET}-character budget for session-start output",
            "shorten what it prints",
        )
        return
    report.notes.append(f"{shown}: {where}: prints {size} characters, {BUDGET - size} left of the {BUDGET} budget")


def run(root: Path, directory: Path, command: str, args: Sequence[str] | None) -> tuple[str | None, str]:
    """(what the hook printed, "") when it runs and exits 0, or (None, why it failed). With args it's run
    directly, without, through `sh -c`, as Claude Code runs it on macOS and Linux (design D3)."""
    plugin_root = str(directory.resolve())
    if args is not None:
        argv = [command.replace(PLUGIN_ROOT, plugin_root), *(a.replace(PLUGIN_ROOT, plugin_root) for a in args)]
    else:
        argv = ["sh", "-c", command]
    try:
        completed = subprocess.run(
            argv,
            cwd=root,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": plugin_root},
            capture_output=True,
            timeout=TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, f"didn't finish within {TIMEOUT} seconds"
    except OSError as error:
        return None, f"can't be run ({error})"
    if completed.returncode != 0:
        return None, f"exits {completed.returncode}"
    try:
        return completed.stdout.decode("utf-8"), ""
    except UnicodeDecodeError as error:
        return None, f"prints something that isn't UTF-8 ({error})"
