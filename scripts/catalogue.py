# /// script
# requires-python = ">=3.14"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Validate the marketplace manifest, each plugin it lists, and every skill's frontmatter.

Usage: uv run scripts/catalogue.py [--root DIR]

Claude Code ignores much of what can be wrong in these files: an unknown key is dropped, a skill
whose name doesn't match its directory still loads. This refuses them before they're published
(spec: catalogue-validation). Every problem is one line, `<file>: <key>: <what>. Fix: <what to do>`,
and every problem in the run is reported. Exit 0 when there are none, 1 when there are.

The rules come from Claude Code's documentation (code.claude.com/docs/en/plugin-marketplaces,
plugins/marketplace-reference, plugins-reference, skills) and the Agent Skills specification
(agentskills.io/specification), taking the stricter rule where they differ (design D2). The keys
each object takes are the constants below, in one place (design D3): when a plugin needs a field
Claude Code has added, add it there.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Hashable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

MANIFEST = Path(".claude-plugin") / "marketplace.json"
PLUGIN_MANIFEST = Path(".claude-plugin") / "plugin.json"

MARKETPLACE_NAME = "troupe-run"
"""The marketplace this repository publishes (owner, 2026-12-06). Users type it after the `@`."""

MARKETPLACE_KEYS = frozenset({"$schema", "name", "owner", "plugins", "description", "version", "metadata"})
OWNER_KEYS = frozenset({"name", "email", "url"})
METADATA_KEYS = frozenset({"description", "version", "pluginRoot"})

PLUGIN_MANIFEST_KEYS = frozenset({
    "$schema", "name", "displayName", "version", "description", "author", "homepage", "repository",
    "license", "keywords", "metadata", "icon", "documentationUrl", "supportUrl", "privacyPolicyUrl",
    "termsOfServiceUrl", "defaultEnabled", "engines", "network", "dependencies", "userConfig", "types",
    "channels", "skills", "commands", "agents", "hooks", "mcpServers", "lspServers", "outputStyles",
    "workflows", "experimental",
})  # fmt: skip
"""plugin.json's documented fields (plugins-reference, "Fields")."""

DIRECTORY_LISTING_KEYS = frozenset(
    {"icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"}
)

PLUGIN_ENTRY_KEYS = (
    frozenset({"source", "category", "tags", "strict", "relevance"})
    | (PLUGIN_MANIFEST_KEYS - DIRECTORY_LISTING_KEYS)
)
"""A marketplace entry's documented fields, plus every plugin.json field but the directory
listing's (marketplace-reference, "Plugin entries"). `headers` and `headersHelper` are left out:
they're for archive sources, which this marketplace doesn't take (design D5)."""

PLUGIN_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
"""Kebab-case: what users type after `/plugin install`."""
MARKETPLACE_NAME_FORMAT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")

SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*\Z")
"""Agent Skills: lowercase letters, digits and single hyphens, not at either end."""
SKILL_NAME_MAX = 64
DESCRIPTION_MAX = 1024
LISTING_MAX = 1536
"""Claude Code's skill listing keeps this much of `description` and `when_to_use` together."""
COMPATIBILITY_MAX = 500

EXCLUDED_DIRECTORIES = frozenset({".git", "openspec"})
"""Top-level directories whose SKILL.md files aren't skills (design D6)."""


# --- Problems -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Problem:
    path: str
    key: str
    what: str
    fix: str

    def __str__(self) -> str:
        return f"{self.path}: {self.key}: {self.what}. Fix: {self.fix}."


class Report:
    """The problems found so far."""

    def __init__(self) -> None:
        self.problems: list[Problem] = []

    def add(self, path: str, key: str, what: str, fix: str) -> None:
        self.problems.append(Problem(path, key, what, fix))

    def unknown_keys(self, path: str, where: str, found: Mapping[str, object], known: frozenset[str]) -> None:
        for key in found:
            if key not in known:
                self.add(
                    path,
                    f"{where}{key}",
                    f"isn't a key {where.rstrip('.') or 'this file'} takes; it takes {', '.join(sorted(known))}",
                    "correct its spelling, or, if Claude Code documents it, add it to scripts/catalogue.py",
                )


# --- Reading --------------------------------------------------------------------------------------


class DuplicateKey(ValueError):
    pass


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKey(key)
        result[key] = value
    return result


def read_json(path: Path, shown: str, report: Report) -> object | None:
    """The file's JSON, or None after reporting why it can't be read. A repeated key is refused:
    Python's json keeps the last value silently."""
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicates)
    except DuplicateKey as error:
        report.add(shown, str(error), "appears twice in one of the file's objects", "keep one")
    except json.JSONDecodeError as error:
        report.add(shown, "json", f"isn't valid JSON ({error})", "correct the syntax")
    except (OSError, UnicodeDecodeError) as error:
        report.add(shown, "file", f"can't be read ({error})", "make it a readable UTF-8 file")
    return None


class UnhashableKey(ValueError):
    pass


class _StrictLoader(yaml.SafeLoader):
    """PyYAML's safe loader, refusing a key written twice instead of keeping the last one."""


MERGE_TAG = "tag:yaml.org,2002:merge"


def _refuse_repeats(loader: _StrictLoader, node: yaml.MappingNode, seen: set[int] | None = None) -> None:
    """Refuse a key written twice in this mapping, or in a mapping merged into it. A merged value
    may be overridden by a key written here, as YAML says, so the two aren't compared. Each node is
    looked at once, so an anchor that merges itself ends."""
    seen = set() if seen is None else seen
    if id(node) in seen:
        return
    seen.add(id(node))
    written: set[object] = set()
    for key_node, value_node in node.value:
        if key_node.tag == MERGE_TAG:
            merged = value_node.value if isinstance(value_node, yaml.SequenceNode) else [value_node]
            for item in merged:
                if isinstance(item, yaml.MappingNode):
                    _refuse_repeats(loader, item, seen)
            continue
        key = loader.construct_object(key_node, deep=True)
        if not isinstance(key, Hashable):
            raise UnhashableKey(repr(key))
        if key in written:
            raise DuplicateKey(str(key))
        written.add(key)


def _construct_mapping(loader: _StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict[object, object]:
    _refuse_repeats(loader, node)
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


# --- The manifest ---------------------------------------------------------------------------------


def check_marketplace(root: Path, report: Report) -> None:
    shown = MANIFEST.as_posix()
    path = root / MANIFEST
    if not path.is_file():
        report.add(
            shown,
            "file",
            "is missing",
            f'add it, declaring "name": "{MARKETPLACE_NAME}", an "owner" with a "name", and "plugins"',
        )
        return
    data = read_json(path, shown, report)
    if data is None:
        return
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", 'make it an object with "name", "owner" and "plugins"')
        return
    report.unknown_keys(shown, "", data, MARKETPLACE_KEYS)
    _check_marketplace_name(shown, data, report)
    _check_owner(shown, data, report)
    _check_optional_strings(shown, "", data, ("$schema", "description", "version"), report)
    _check_metadata(shown, data, report)
    plugins = data.get("plugins")
    if "plugins" not in data:
        report.add(shown, "plugins", "is missing", 'add "plugins", an array of plugin entries (it may be empty)')
    elif not isinstance(plugins, list):
        report.add(shown, "plugins", "isn't an array", "make it an array of plugin entries")
    else:
        check_entries(root, shown, plugins, report)


def _check_marketplace_name(shown: str, data: Mapping[str, object], report: Report) -> None:
    name = data.get("name")
    if name is None:
        report.add(shown, "name", "is missing", f'add "name": "{MARKETPLACE_NAME}"')
    elif not isinstance(name, str) or not MARKETPLACE_NAME_FORMAT.match(name) or ".." in name:
        report.add(
            shown,
            "name",
            f"{name!r} isn't a marketplace name (letters, digits, '.', '_' and '-', starting with a letter or digit)",
            f'use "{MARKETPLACE_NAME}"',
        )
    elif name != MARKETPLACE_NAME:
        report.add(
            shown,
            "name",
            f"is {name!r}, but this repository publishes {MARKETPLACE_NAME!r}",
            f"use {MARKETPLACE_NAME!r}, or rename it here and in MARKETPLACE_NAME in scripts/catalogue.py together",
        )


def _check_owner(shown: str, data: Mapping[str, object], report: Report) -> None:
    owner = data.get("owner")
    if owner is None:
        report.add(shown, "owner", "is missing", 'add "owner": {"name": "..."}')
        return
    if not isinstance(owner, dict):
        report.add(shown, "owner", "isn't an object", 'make it {"name": "..."}, with optional "email" and "url"')
        return
    report.unknown_keys(shown, "owner.", owner, OWNER_KEYS)
    name = owner.get("name")
    if not isinstance(name, str) or not name.strip():
        report.add(shown, "owner.name", "is missing or empty", "give the maintainer's name as a string")
    _check_optional_strings(shown, "owner.", owner, ("email", "url"), report)


def _check_metadata(shown: str, data: Mapping[str, object], report: Report) -> None:
    if "metadata" not in data:
        return
    metadata = data["metadata"]
    if not isinstance(metadata, dict):
        report.add(shown, "metadata", "isn't an object", "make it an object, or remove it")
        return
    report.unknown_keys(shown, "metadata.", metadata, METADATA_KEYS)
    _check_optional_strings(shown, "metadata.", metadata, tuple(METADATA_KEYS), report)


def _check_optional_strings(
    shown: str, where: str, data: Mapping[str, object], keys: Sequence[str], report: Report
) -> None:
    for key in keys:
        if key in data and not isinstance(data[key], str):
            report.add(shown, f"{where}{key}", "isn't a string", "make it a string, or remove it")


# --- Plugin entries -------------------------------------------------------------------------------


def check_entries(root: Path, shown: str, entries: Sequence[object], report: Report) -> None:
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        where = f"plugins[{index}]"
        if not isinstance(entry, dict):
            report.add(shown, where, "isn't an object", 'make it {"name": "...", "source": "./..."}')
            continue
        report.unknown_keys(shown, f"{where}.", entry, PLUGIN_ENTRY_KEYS)
        name = _check_entry_name(shown, where, entry, report)
        if name is not None:
            if name in seen:
                report.add(shown, f"{where}.name", f"{name!r} is already another entry's name", "give each plugin its own name")
            seen.add(name)
        _check_entry_fields(shown, where, entry, report)
        directory = _check_source(root, shown, where, entry, report)
        if directory is not None:
            check_plugin_manifest(root, directory, name, report)


def _check_entry_name(shown: str, where: str, entry: Mapping[str, object], report: Report) -> str | None:
    name = entry.get("name")
    if name is None:
        report.add(shown, f"{where}.name", "is missing", "add the plugin's name, in kebab-case")
        return None
    if not isinstance(name, str) or not PLUGIN_NAME.match(name):
        report.add(
            shown,
            f"{where}.name",
            f"{name!r} isn't kebab-case (lowercase letters and digits, in words joined by single hyphens)",
            "rename it, for example troupe-decisions",
        )
        return None
    return name


def _check_entry_fields(shown: str, where: str, entry: Mapping[str, object], report: Report) -> None:
    _check_optional_strings(shown, f"{where}.", entry, ("description", "version", "category", "displayName"), report)
    for key in ("tags", "keywords"):
        value = entry.get(key)
        if key in entry and not (isinstance(value, list) and all(isinstance(item, str) for item in value)):
            report.add(shown, f"{where}.{key}", "isn't an array of strings", "make it one, or remove it")
    for key in ("strict", "defaultEnabled"):
        if key in entry and not isinstance(entry[key], bool):
            report.add(shown, f"{where}.{key}", "isn't true or false", "make it a JSON boolean, or remove it")


def _check_source(root: Path, shown: str, where: str, entry: Mapping[str, object], report: Report) -> Path | None:
    """The plugin's directory, or None after reporting why its source isn't one here (design D5)."""
    key = f"{where}.source"
    source = entry.get("source")
    if source is None:
        report.add(shown, key, "is missing", 'add "source": "./<the plugin\'s directory>"')
        return None
    if not isinstance(source, str):
        report.add(
            shown,
            key,
            "isn't a relative path: the marketplace lists only plugins kept in this repository",
            'move the plugin into this repository and give "source": "./<its directory>"',
        )
        return None
    if not source.startswith("./"):
        report.add(shown, key, f"{source!r} doesn't start with './'", 'write it as "./<the plugin\'s directory>"')
        return None
    if "\\" in source:
        report.add(shown, key, f"{source!r} has a backslash", "separate its parts with '/'")
        return None
    if ".." in source.split("/"):
        report.add(shown, key, f"{source!r} has a '..' segment", "name a directory inside this repository without '..'")
        return None
    directory = (root / source).resolve()
    if directory == root.resolve():
        report.add(shown, key, f"{source!r} is the repository's root", "give the plugin a directory of its own")
        return None
    if not directory.is_relative_to(root.resolve()):
        report.add(shown, key, f"{source!r} leaves the repository", "name a directory inside this repository")
        return None
    if not directory.is_dir():
        report.add(shown, key, f"{source!r} isn't a directory", "create the plugin's directory, or correct the path")
        return None
    return directory


def check_plugin_manifest(root: Path, directory: Path, name: str | None, report: Report) -> None:
    """The plugin's plugin.json, if it has one. With no valid entry name (already reported), its keys
    are still checked, but its name has nothing to match."""
    path = directory / PLUGIN_MANIFEST
    if not path.is_file():
        return
    shown = path.relative_to(root.resolve()).as_posix()
    data = read_json(path, shown, report)
    if data is None:
        return
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", 'make it an object with "name"')
        return
    report.unknown_keys(shown, "", data, PLUGIN_MANIFEST_KEYS)
    manifest_name = data.get("name")
    if not isinstance(manifest_name, str) or not manifest_name:
        report.add(shown, "name", "is missing or isn't a string", f'add "name": "{name or "<the entry\'s name>"}"')
    elif name is not None and manifest_name != name:
        report.add(
            shown,
            "name",
            f"is {manifest_name!r}, but the marketplace lists this plugin as {name!r}",
            "use one name in both",
        )
    _check_optional_strings(shown, "", data, ("description", "version", "license"), report)
    keywords = data.get("keywords")
    if "keywords" in data and not (isinstance(keywords, list) and all(isinstance(k, str) for k in keywords)):
        report.add(shown, "keywords", "isn't an array of strings", "make it one, or remove it")


# --- Skills ---------------------------------------------------------------------------------------


def skill_files(root: Path) -> list[Path]:
    """Every SKILL.md outside .git/ and openspec/, as reached from the root, following links.

    A file reached through two directories with the same name (a link and its target) is listed
    once; through two different names, it's listed under each, so each name is checked against it
    (design D6). Sorted, so `.agents/` is reached before `.claude/`.
    """
    found: list[Path] = []
    seen: set[tuple[Path, str]] = set()
    visited: set[Path] = set()
    for directory, names, files in os.walk(root, followlinks=True):
        here = Path(directory)
        if "SKILL.md" in files:
            key = ((here / "SKILL.md").resolve(), here.name)
            if key not in seen:
                seen.add(key)
                found.append(here / "SKILL.md")
        real = here.resolve()
        if real in visited:
            names[:] = []  # its contents were walked already; this also stops a link loop
            continue
        visited.add(real)
        if here == root:
            names[:] = [name for name in names if name not in EXCLUDED_DIRECTORIES]
        names.sort()
    return found


def frontmatter(text: str) -> str | None:
    """The YAML between the opening and closing `---` lines, or None when there isn't any."""
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        return None
    for index, line in enumerate(lines[1:], start=1):
        if line.rstrip() == "---":
            return "\n".join(lines[1:index])
    return None


def check_skill(root: Path, path: Path, report: Report) -> None:
    shown = path.relative_to(root).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        report.add(shown, "file", f"can't be read ({error})", "make it a readable UTF-8 file")
        return
    if text.startswith("\ufeff"):
        report.add(shown, "file", "starts with a byte-order mark, before the frontmatter's '---'", "save it as UTF-8 without one")
        return
    block = frontmatter(text)
    if block is None:
        report.add(
            shown,
            "frontmatter",
            "is missing: the file must start with a '---' line and close the frontmatter with another",
            "add frontmatter with name and description",
        )
        return
    try:
        data = yaml.load(block, Loader=_StrictLoader)  # noqa: S506 - a SafeLoader subclass
    except DuplicateKey as error:
        report.add(shown, str(error), "appears twice in one of the frontmatter's mappings", "keep one")
        return
    except UnhashableKey as error:
        report.add(shown, "frontmatter", f"has a key that isn't a plain value ({error})", "write keys as plain words")
        return
    except yaml.YAMLError as error:
        report.add(shown, "frontmatter", f"isn't valid YAML ({error})".replace("\n", " "), "correct the syntax")
        return
    if not isinstance(data, dict):
        report.add(shown, "frontmatter", "isn't a YAML mapping", "write it as key: value lines")
        return
    report.unknown_keys(shown, "", data, frozenset(SKILL_KEYS))
    _check_skill_name(shown, path.parent.name, data, report)
    _check_description(shown, data, report)
    for key, (check, expected) in SKILL_KEYS.items():
        if key in data and key not in ("name", "description") and not check(data[key]):
            report.add(shown, key, f"takes {expected}", f"make it {expected}, or remove it")


def _check_skill_name(shown: str, directory: str, data: Mapping[str, object], report: Report) -> None:
    name = data.get("name")
    if name is None:
        report.add(shown, "name", "is missing", f"add name: {directory}")
    elif not isinstance(name, str) or not SKILL_NAME.match(name) or len(name) > SKILL_NAME_MAX:
        report.add(
            shown,
            "name",
            f"{name!r} isn't a skill name: 1 to {SKILL_NAME_MAX} lowercase letters, digits and single hyphens, "
            "not starting or ending with a hyphen",
            "rename it, and its directory to match",
        )
    elif name != directory:
        report.add(
            shown,
            "name",
            f"is {name!r}, but the skill's directory is {directory!r}",
            "make the name and the directory the same",
        )


def _check_description(shown: str, data: Mapping[str, object], report: Report) -> None:
    description = data.get("description")
    if description is not None and not isinstance(description, str):
        report.add(shown, "description", f"isn't a string (YAML read it as {type(description).__name__})", "quote it")
        return
    if description is None or not description.strip():
        report.add(shown, "description", "is missing or empty", "say what the skill does and when to use it")
        return
    if len(description) > DESCRIPTION_MAX:
        report.add(
            shown,
            "description",
            f"is {len(description)} characters, over the limit of {DESCRIPTION_MAX}",
            "shorten it",
        )
    when = data.get("when_to_use")
    listed = len(description) + (len(when) if isinstance(when, str) else 0)
    if listed > LISTING_MAX:
        report.add(
            shown,
            "description",
            f"with when_to_use is {listed} characters, over the {LISTING_MAX} Claude Code's skill listing keeps",
            "shorten them",
        )


def _string(value: object) -> bool:
    return isinstance(value, str)


def _strings(value: object) -> bool:
    return isinstance(value, str) or (isinstance(value, list) and all(isinstance(item, str) for item in value))


def _boolean(value: object) -> bool:
    return isinstance(value, bool)


def _mapping(value: object) -> bool:
    return isinstance(value, dict)


def _string_map(value: object) -> bool:
    return isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())


def _compatibility(value: object) -> bool:
    return isinstance(value, str) and 1 <= len(value) <= COMPATIBILITY_MAX


def _one_of(*allowed: str) -> Callable[[object], bool]:
    return lambda value: value in allowed


SKILL_KEYS: Mapping[str, tuple[Callable[[object], bool], str]] = {
    # The Agent Skills specification's fields.
    "name": (_string, "a string"),
    "description": (_string, "a string"),
    "license": (_string, "a string"),
    "compatibility": (_compatibility, f"a string of 1 to {COMPATIBILITY_MAX} characters"),
    "metadata": (_string_map, "a mapping of strings to strings"),
    "allowed-tools": (_strings, "a string or a list of strings"),
    # Claude Code's (code.claude.com/docs/en/skills).
    "when_to_use": (_string, "a string"),
    "argument-hint": (_string, "a string"),
    "arguments": (_strings, "a string or a list of strings"),
    "disable-model-invocation": (_boolean, "true or false"),
    "user-invocable": (_boolean, "true or false"),
    "disallowed-tools": (_strings, "a string or a list of strings"),
    "model": (_string, "a string"),
    "effort": (_one_of("low", "medium", "high", "xhigh", "max"), "one of low, medium, high, xhigh, max"),
    "context": (_one_of("fork"), "fork"),
    "agent": (_string, "a string"),
    "background": (_boolean, "true or false"),
    "hooks": (_mapping, "a mapping of event names"),
    "paths": (_strings, "a string or a list of strings"),
    "shell": (_one_of("bash", "powershell"), "bash or powershell"),
}
"""Each key a skill's frontmatter may hold, with its type check and how the type is described."""


# --- The run --------------------------------------------------------------------------------------


def inputs(root: Path) -> list[Path]:
    """Every file the validation reads, for the check that no skipped path is one (design D9)."""
    files = [root / MANIFEST]
    manifest = root / MANIFEST
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        plugins = data.get("plugins") if isinstance(data, dict) else None
        for entry in plugins if isinstance(plugins, list) else []:
            source = entry.get("source") if isinstance(entry, dict) else None
            if isinstance(source, str):
                files.append(root / source / PLUGIN_MANIFEST)
    return [*files, *skill_files(root)]


def validate(root: Path) -> tuple[list[Problem], int]:
    """Every problem in the catalogue under root, and the number of skills checked."""
    report = Report()
    check_marketplace(root, report)
    skills = skill_files(root)
    for path in skills:
        check_skill(root, path, report)
    return report.problems, len(skills)


def iter_lines(problems: Sequence[Problem], skills: int) -> Iterator[str]:
    for problem in problems:
        yield str(problem)
    if problems:
        yield f"catalogue: {len(problems)} problem{'s' if len(problems) != 1 else ''}"
    else:
        yield f"catalogue: the manifest and {skills} skill{'s' if skills != 1 else ''} are valid"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="the repository to validate (default: this one)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    problems, skills = validate(root)
    for line in iter_lines(problems, skills):
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
