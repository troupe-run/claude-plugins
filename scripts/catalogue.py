# /// script
# requires-python = ">=3.15"
# dependencies = ["pyyaml==6.0.3"]
# ///
"""Validate the marketplace manifest, each plugin it lists, every skill's frontmatter, and a
plugin's event table with the event lines its Markdown shows.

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

import plugin_hooks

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

VERSION_FORMAT = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
"""A plugin's version: `<major>.<minor>.<patch>`, the form release-please writes (the release-plugins change)."""

RELEASE_CONFIG = Path("release-please-config.json")
RELEASE_MANIFEST = Path(".release-please-manifest.json")
"""release-please's config and manifest. Each listed plugin is a component of its own, writing its version into
its plugin.json and its marketplace entry (the release-plugins change, design D1 and D7)."""
RELEASE_TYPE = "simple"
PLUGIN_VERSION_FILE = {"type": "json", "path": PLUGIN_MANIFEST.as_posix(), "jsonpath": "$.version"}


def marketplace_version_file(name: str) -> dict[str, str]:
    """The extra file that writes the plugin's version into its marketplace entry."""
    return {"type": "json", "path": f"/{MANIFEST.as_posix()}", "jsonpath": f"$.plugins[?(@.name=='{name}')].version"}


EXCLUDED_DIRECTORIES = frozenset({".git", "openspec"})
"""Top-level directories whose SKILL.md files aren't skills (design D6)."""

EVENT_TABLE = Path("contract") / "events.json"
"""A plugin's event table: the messages its skills exchange (the skills-plugins change, design D9)."""
EVENT_TABLE_KEYS = frozenset({"version", "handlings", "events", "replies"})
EVENT_TABLE_REQUIRED = ("version", "handlings", "events")
HANDLINGS = ("act", "raise", "hold", "ignore")
EVENT_KEYS = frozenset({"from", "handling", "meaning"})
EVENT_SENDERS = ("worker", "tooling")
REPLY_KEYS = frozenset({"from", "meaning"})
REPLY_SENDERS = ("orchestrator",)

EVENT_LINE_ISSUE = re.compile(r"(?:(?:[a-z0-9][a-z0-9-]*/)?[a-z][a-z0-9-]*|<repo>)?#(?:<n>|[0-9]+) ")
"""What starts an event line in a code span: an issue (`#<n>`, `#12`, `<repo>#<n>`, `infrastructure#489`,
`troupe-run/infrastructure#489`) and a space."""
PLACEHOLDER = re.compile(r"<[^<>`]+>")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
BACKTICKS = re.compile(r"`+")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")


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
        self.notes: list[str] = []
        """What passed but is worth seeing: each session-start hook's size (spec: catalogue-validation)."""

    def add(self, path: str, key: str, what: str, fix: str) -> None:
        self.problems.append(Problem(path, key, what, fix))

    def unknown_keys(
        self, path: str, where: str, found: Mapping[str, object], known: frozenset[str], keys_in: str = "catalogue.py"
    ) -> None:
        """Report each key not in known. keys_in names the script under scripts/ that holds the known keys."""
        for key in found:
            if key not in known:
                self.add(
                    path,
                    f"{where}{key}",
                    f"isn't a key {where.rstrip('.') or 'this file'} takes; it takes {', '.join(sorted(known))}",
                    f"correct its spelling, or, if Claude Code documents it, add it to scripts/{keys_in}",
                )


@dataclass(frozen=True)
class Component:
    """A listed plugin as release-please sees it: its name, its directory relative to the root, and its version
    when plugin.json and the entry give the same valid one (None when that's already been reported)."""

    name: str
    directory: str
    version: str | None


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
        components, claimed = check_entries(root, shown, plugins, report)
        check_release(root, components, claimed, required=bool(plugins), report=report)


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


def check_entries(
    root: Path, shown: str, entries: Sequence[object], report: Report
) -> tuple[list[Component], set[str]]:
    """Every entry's problems. Returns the entries that are release components (a valid name and directory),
    and every directory an entry's source names, valid or not, so a package isn't reported as having no plugin
    when its entry's fault is already reported."""
    seen: set[str] = set()
    components: list[Component] = []
    claimed: set[str] = set()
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
        source = entry.get("source")
        if isinstance(source, str):
            claimed.add(source.removeprefix("./").rstrip("/"))
        directory = _check_source(root, shown, where, entry, report)
        if directory is not None:
            entry_version = _check_entry_version(shown, where, entry, report)
            version = check_plugin_manifest(root, directory, name, report, entry.get("version"))
            check_event_table(root, directory, report)
            plugin_hooks.check_hooks(root, directory, read_json, report)
            if name is not None:
                relative = directory.relative_to(root.resolve()).as_posix()
                agreed = version if version is not None and version == entry_version else None
                components.append(Component(name, relative, agreed))
    return components, claimed


def _check_entry_version(shown: str, where: str, entry: Mapping[str, object], report: Report) -> str | None:
    """The entry's version when it's a valid one. release-please writes it, and skips an entry that has none
    (design D7), so it's required. A non-string is already reported with the entry's other fields."""
    version = entry.get("version")
    if "version" not in entry:
        report.add(
            shown,
            f"{where}.version",
            "is missing",
            "add the plugin's version, the same as its plugin.json's; release-please moves both",
        )
        return None
    if not isinstance(version, str):
        return None
    if not VERSION_FORMAT.match(version):
        report.add(shown, f"{where}.version", f"{version!r} isn't a version", "write it as <major>.<minor>.<patch>")
        return None
    return version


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


def check_plugin_manifest(
    root: Path, directory: Path, name: str | None, report: Report, entry_version: object = None
) -> str | None:
    """The plugin's plugin.json, which every listed plugin needs: release-please writes the plugin's
    version there (the release-plugins change, design D7). With no valid entry name (already reported),
    its keys are still checked, but its name has nothing to match. Its version is required, and must
    agree with the entry's: Claude Code reads plugin.json's, so a different entry version would mislead
    (the skills-plugins change, design D11). Returns the version when it's a valid one."""
    path = directory / PLUGIN_MANIFEST
    shown = path.relative_to(root.resolve()).as_posix()
    if not path.is_file():
        report.add(
            shown,
            "file",
            "is missing",
            f'add it with "name": "{name or "<the entry\'s name>"}" and the plugin\'s "version"',
        )
        return None
    data = read_json(path, shown, report)
    if data is None:
        return None
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", 'make it an object with "name" and "version"')
        return None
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
    version = data.get("version")
    if "version" not in data:
        report.add(shown, "version", "is missing", "add the plugin's version, the same as its marketplace entry's")
    elif isinstance(version, str) and not VERSION_FORMAT.match(version):
        report.add(shown, "version", f"{version!r} isn't a version", "write it as <major>.<minor>.<patch>")
        version = None
    elif isinstance(version, str) and isinstance(entry_version, str) and version != entry_version:
        report.add(
            shown,
            "version",
            f"is {version!r}, but the marketplace lists this plugin at {entry_version!r}",
            "give both the same version",
        )
    keywords = data.get("keywords")
    if "keywords" in data and not (isinstance(keywords, list) and all(isinstance(k, str) for k in keywords)):
        report.add(shown, "keywords", "isn't an array of strings", "make it one, or remove it")
    return version if isinstance(version, str) else None


# --- Releases -------------------------------------------------------------------------------------


def check_release(
    root: Path, components: Sequence[Component], claimed: set[str], *, required: bool, report: Report
) -> None:
    """release-please's config and manifest against the catalogue (spec: catalogue-validation, "Every listed
    plugin is a release component" and "The release manifest records each plugin's version"). Each fault checked
    here is one release-please passes over without failing (design D7). The files are needed once a plugin is
    listed; a marketplace with none needs no release setup, but a file that exists is checked."""
    packages = _check_release_config(root, components, claimed, required, report)
    _check_release_manifest(root, components, packages, required, report)


def _read_release_file(root: Path, relative: Path, required: bool, what: str, report: Report) -> dict | None:
    shown = relative.as_posix()
    path = root / relative
    if not path.is_file():
        if required:
            report.add(shown, "file", "is missing", f"add it, with {what} (README, \"Releases\")")
        return None
    data = read_json(path, shown, report)
    if data is None:
        return None
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", f"make it an object with {what}")
        return None
    return data


def _check_release_config(
    root: Path, components: Sequence[Component], claimed: set[str], required: bool, report: Report
) -> set[str] | None:
    """The config's packages, or None when they can't be read (already reported)."""
    shown = RELEASE_CONFIG.as_posix()
    data = _read_release_file(root, RELEASE_CONFIG, required, '"signoff" and one package per plugin', report)
    if data is None:
        return None
    signoff = data.get("signoff")
    if not isinstance(signoff, str) or not signoff.strip():
        report.add(
            shown,
            "signoff",
            "is missing or empty, but main requires DCO and the release pull request's commits must be signed off",
            "set it to the release App's bot, \"<name> <email>\", as troupe's config does",
        )
    packages = data.get("packages")
    if not isinstance(packages, dict):
        report.add(shown, "packages", "is missing or isn't an object", "make it an object with one package per plugin")
        return None
    for component in components:
        package = packages.get(component.directory)
        where = f"packages.{component.directory}"
        if component.directory not in packages:
            report.add(
                shown,
                where,
                f"is missing, so plugin {component.name!r} is never released",
                f'add a package for it: "component": "{component.name}", "release-type": "{RELEASE_TYPE}" and its '
                "two extra files",
            )
        elif not isinstance(package, dict):
            report.add(shown, where, "isn't an object", f'make it an object with "component": "{component.name}"')
        else:
            _check_package(shown, where, component, package, report)
    for directory in packages:
        if directory not in claimed:
            report.add(
                shown,
                f"packages.{directory}",
                "isn't a listed plugin's directory",
                "remove the package, or list its plugin in .claude-plugin/marketplace.json",
            )
    return set(packages)


def _check_package(
    shown: str, where: str, component: Component, package: Mapping[str, object], report: Report
) -> None:
    if package.get("component") != component.name:
        report.add(
            shown,
            f"{where}.component",
            f"is {package.get('component')!r}, not the plugin's name",
            f'set it to "{component.name}", which names its tags and changelog',
        )
    if package.get("release-type") != RELEASE_TYPE:
        report.add(
            shown,
            f"{where}.release-type",
            f"is {package.get('release-type')!r}, not {RELEASE_TYPE!r}",
            f'set it to "{RELEASE_TYPE}": the version files are its extra files (design D1)',
        )
    extra_files = package.get("extra-files")
    written = extra_files if isinstance(extra_files, list) else []
    for needed, place in (
        (PLUGIN_VERSION_FILE, "its plugin.json"),
        (marketplace_version_file(component.name), "its entry in .claude-plugin/marketplace.json"),
    ):
        if needed not in written:
            report.add(
                shown,
                f"{where}.extra-files",
                f"doesn't write the version into {place}",
                f"add {json.dumps(needed)}",
            )


def _check_release_manifest(
    root: Path, components: Sequence[Component], packages: set[str] | None, required: bool, report: Report
) -> None:
    shown = RELEASE_MANIFEST.as_posix()
    data = _read_release_file(root, RELEASE_MANIFEST, required, "each plugin's directory and its version", report)
    if data is None:
        return
    by_directory = {component.directory: component for component in components}
    expected = packages if packages is not None else set(by_directory)
    for directory in sorted(expected - set(data)):
        component = by_directory.get(directory)
        version = component.version if component is not None and component.version else "<its version>"
        report.add(
            shown,
            directory,
            "is missing, but release-please-config.json has its package",
            f'add "{directory}": "{version}"',
        )
    for directory, version in data.items():
        if directory not in expected:
            report.add(
                shown,
                directory,
                "isn't a package in release-please-config.json",
                "remove it, or add its package there",
            )
            continue
        if not isinstance(version, str) or not VERSION_FORMAT.match(version):
            report.add(shown, directory, f"{version!r} isn't a version", "write it as <major>.<minor>.<patch>")
            continue
        component = by_directory.get(directory)
        if component is not None and component.version is not None and version != component.version:
            report.add(
                shown,
                directory,
                f"is {version!r}, but plugin {component.name!r} is at {component.version!r} in its plugin.json and "
                "marketplace entry",
                "give all three the same version; release-please moves them together, so don't bump one by hand",
            )


# --- Event tables ---------------------------------------------------------------------------------


def check_event_table(root: Path, directory: Path, report: Report) -> None:
    """The plugin's contract/events.json, if it has one, and every event line its Markdown shows."""
    path = directory / EVENT_TABLE
    if not path.is_file():
        return
    shown = path.relative_to(root.resolve()).as_posix()
    data = read_json(path, shown, report)
    if data is None:
        return
    if not isinstance(data, dict):
        report.add(shown, "json", "isn't a JSON object", 'make it an object with "version", "handlings" and "events"')
        return
    report.unknown_keys(shown, "", data, EVENT_TABLE_KEYS)
    for key in EVENT_TABLE_REQUIRED:
        if key not in data:
            report.add(shown, key, "is missing", f"add {key!r}, as the catalogue-validation spec describes")
    version = data.get("version")
    if "version" in data and not (type(version) is int and version == 1):
        report.add(shown, "version", f"is {version!r}, not 1", "set it to the number 1")
    _check_handlings(shown, data.get("handlings"), "handlings" in data, report)
    events = _check_messages(shown, data, "events", EVENT_KEYS, EVENT_SENDERS, report)
    replies = _check_messages(shown, data, "replies", REPLY_KEYS, REPLY_SENDERS, report)
    for name in sorted(events & replies):
        report.add(
            shown,
            f"replies[{name!r}]",
            "is also an event, so an event line naming it could be read two ways",
            "give the reply a name no event has",
        )
    names = events | replies
    for document in event_documents(directory):
        check_event_lines(root, document, names, report)


def _check_handlings(shown: str, handlings: object, present: bool, report: Report) -> None:
    if not present:
        return
    if not isinstance(handlings, dict):
        report.add(shown, "handlings", "isn't an object", f"make it an object naming {', '.join(HANDLINGS)}")
        return
    for name in HANDLINGS:
        if name not in handlings:
            report.add(shown, f"handlings[{name!r}]", "is missing", "add it, saying what the orchestrator does")
        elif not _text(handlings[name]):
            report.add(shown, f"handlings[{name!r}]", "isn't a non-empty string", "say what the orchestrator does")
    for name in handlings:
        if name not in HANDLINGS:
            report.add(
                shown,
                f"handlings[{name!r}]",
                f"isn't a handling; the handlings are {', '.join(HANDLINGS)}",
                "remove it, or correct its spelling",
            )


def _check_messages(
    shown: str,
    data: Mapping[str, object],
    group: str,
    keys: frozenset[str],
    senders: Sequence[str],
    report: Report,
) -> set[str]:
    """The names of the group's well-named messages, after reporting each fault in the group."""
    if group not in data:
        return set()
    messages = data[group]
    if not isinstance(messages, dict):
        report.add(shown, group, "isn't an object", "make it an object from each name to its definition")
        return set()
    if group == "events" and not messages:
        report.add(shown, group, "is empty", "define the events the skills send")
    names: set[str] = set()
    for name, message in messages.items():
        where = f"{group}[{name!r}]"
        if not name.strip() or name != name.strip() or "`" in name:
            report.add(shown, where, "isn't a usable name", "give it a name with no backtick or edge spaces")
            continue
        names.add(name)
        if not isinstance(message, dict):
            report.add(shown, where, "isn't an object", f"make it an object with {', '.join(sorted(keys))}")
            continue
        report.unknown_keys(shown, f"{where}.", message, keys)
        for key in sorted(keys):
            if key not in message:
                report.add(shown, f"{where}.{key}", "is missing", f"add {key!r}")
        sender = message.get("from")
        if "from" in message and sender not in senders:
            report.add(
                shown, f"{where}.from", f"is {sender!r}", f"set it to {' or '.join(repr(s) for s in senders)}"
            )
        if "handling" in keys and "handling" in message and message["handling"] not in HANDLINGS:
            report.add(
                shown,
                f"{where}.handling",
                f"is {message['handling']!r}; the handlings are {', '.join(HANDLINGS)}",
                "use one of them",
            )
        if "meaning" in message and not _text(message["meaning"]):
            report.add(shown, f"{where}.meaning", "isn't a non-empty string", "say what the message means")
    return names


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


CHANGELOG = "CHANGELOG.md"
"""The changelog release-please writes in a plugin's directory (the release-plugins change, design D8)."""


def event_documents(directory: Path) -> list[Path]:
    """The plugin's Markdown files, whose event lines are checked against its event table. Its changelog is left
    out: release-please writes it from commit subjects, so an event line quoted there is history, not a message the
    skills send, and refusing it would fail the release pull request (design D8)."""
    changelog = directory / CHANGELOG
    return sorted(path for path in directory.rglob("*.md") if path.is_file() and path != changelog)


def without_fences(text: str) -> str:
    """The text with every fenced code block's lines blanked, keeping the line numbers."""
    lines = text.split("\n")
    fence: str | None = None
    for index, line in enumerate(lines):
        match = FENCE.match(line)
        if fence is None:
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = match.group(1)
                lines[index] = ""
        else:
            closes = (
                match is not None
                and match.group(1)[0] == fence[0]
                and len(match.group(1)) >= len(fence)
                and not match.group(2).strip()
            )
            if closes:
                fence = None
            lines[index] = ""
    return "\n".join(lines)


def code_spans(text: str) -> Iterator[tuple[int, str]]:
    """Each inline code span's offset and content, as CommonMark reads them: a run of backticks
    closed by the next run of the same length, within one paragraph, line endings read as spaces. A
    backtick after an odd number of backslashes is escaped; after an even number, it isn't. Indented
    code blocks and fences inside block quotes aren't recognised (the skills-plugins change, design
    D9)."""
    position = 0
    while (opening := BACKTICKS.search(text, position)) is not None:
        escape = opening.start()
        while escape > 0 and text[escape - 1] == "\\":
            escape -= 1
        length = len(opening.group())
        if (opening.start() - escape) % 2:
            # An odd run of backslashes escapes the first backtick; the rest of the run may open a span.
            length -= 1
            if length == 0:
                position = opening.end()
                continue
        closing = re.compile(f"(?<!`)`{{{length}}}(?!`)").search(text, opening.end())
        if closing is None or PARAGRAPH_BREAK.search(text, opening.end(), closing.start()):
            position = opening.end()
            continue
        content = text[opening.end() : closing.start()].replace("\n", " ")
        if content.startswith(" ") and content.endswith(" ") and content.strip():
            content = content[1:-1]
        yield opening.start(), content
        position = closing.end()


def check_event_lines(root: Path, path: Path, names: set[str], report: Report) -> None:
    shown = path.relative_to(root.resolve()).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        report.add(shown, "file", f"can't be read ({error})", "make it a readable UTF-8 file")
        return
    text = without_fences(text)
    for offset, content in code_spans(text):
        issue = EVENT_LINE_ISSUE.match(content)
        if issue is None:
            continue
        rest = content[issue.end() :]
        if rest == "" or PLACEHOLDER.match(rest) or _names_a_message(rest, names):
            continue
        report.add(
            shown,
            f"line {text.count(chr(10), 0, offset) + 1}",
            f"`{content}` names no message the event table defines",
            "start it with one of "
            + (", ".join(f"`{name}`" for name in sorted(names)) or "the table's names (it defines none)")
            + ", or with a placeholder in angle brackets",
        )


def _names_a_message(rest: str, names: set[str]) -> bool:
    """Whether the text after the issue is the longest defined name it starts with, then its end or `: `."""
    matches = [name for name in names if rest.startswith(name)]
    if not matches:
        return False
    after = rest[len(max(matches, key=len)) :]
    return after == "" or after.startswith(": ")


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
    files = [root / MANIFEST, root / RELEASE_CONFIG, root / RELEASE_MANIFEST]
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
                files.extend([root / source / PLUGIN_MANIFEST, root / source / plugin_hooks.HOOKS_FILE])
                table = root / source / EVENT_TABLE
                if table.is_file():
                    files.extend([table, *event_documents(root / source)])
    return [*files, *skill_files(root)]


def validate(root: Path) -> tuple[list[Problem], int, list[str]]:
    """Every problem in the catalogue under root, the number of skills checked, and the notes."""
    report = Report()
    check_marketplace(root, report)
    skills = skill_files(root)
    for path in skills:
        check_skill(root, path, report)
    return report.problems, len(skills), report.notes


def iter_lines(problems: Sequence[Problem], skills: int, notes: Sequence[str] = ()) -> Iterator[str]:
    yield from notes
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
    problems, skills, notes = validate(root)
    for line in iter_lines(problems, skills, notes):
        print(line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
