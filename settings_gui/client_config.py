"""Client configuration migration for the one entry point (0.8.3 U03).

Each agent client names the server in its own configuration file. Before
0.8.3 a client that used the launcher also carried the discovery manifest
and the worker command in its environment. With the one entry point the
settings document carries both, so the client entry needs the launcher and
the settings path only.

This module finds the COMSOL MCP entry of each known client, plans the
smallest edit that brings the entry to the one entry point, applies the edit
with a backup copy beside the file, and restores a backup. Every edit is
textual: each byte outside the edited values is preserved, comments
included. Each edit is checked by parsing the result and comparing it with
the planned structure. A check that fails writes nothing.

Nothing here reads a credential. The module reads one configuration file per
client and touches only the COMSOL MCP entry in it.
"""

from __future__ import annotations

import copy as copy_module
import hashlib
import json
import os
import re
import time
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SETTINGS_ENV = "COMSOL_MCP_SETTINGS_PATH"
# The settings document now carries what these two variables carried.
REMOVED_ENV = ("COMSOL_MCP_DISCOVERY_MANIFEST", "COMSOL_MCP_SHIM_CHILD")
BACKUP_SUFFIX = ".comsol-mcp-backup-"
RECORD_SUFFIX = ".json"
MAX_CONFIG_BYTES = 16 * 1024 * 1024


class ClientConfigError(RuntimeError):
    """A client configuration could not be read, edited, or restored."""

    def __init__(self, reason_code: str, message: str) -> None:
        super().__init__(f"[{reason_code}] {message}")
        self.reason_code = reason_code


@dataclass(frozen=True)
class ClientSpec:
    """One known client and where it keeps its configuration."""

    key: str
    label: str
    relative: Path
    format: str
    # The keys that lead from the document root to the server table.
    section: tuple[str, ...] = ()


CLIENTS: tuple[ClientSpec, ...] = (
    ClientSpec("codex", "Codex CLI", Path(".codex") / "config.toml", "toml"),
    ClientSpec(
        "claude_code",
        "Claude Code",
        Path(".claude.json"),
        "json",
        ("mcpServers",),
    ),
    ClientSpec(
        "zcode", "Zcode CLI", Path(".zcode") / "cli" / "config.json", "json", ("mcp", "servers")
    ),
    ClientSpec(
        "dsh",
        "DSH web profile",
        Path(".dsh") / "profiles" / "web" / "cordis.patch.yml",
        "yaml",
    ),
)


@dataclass(frozen=True)
class EntryView:
    """The part of one client entry that names the server."""

    name: str
    command: str
    args: tuple[str, ...]
    env: tuple[tuple[str, str], ...]

    @property
    def env_dict(self) -> dict[str, str]:
        return dict(self.env)


@dataclass(frozen=True)
class ClientStatus:
    """What one client's configuration holds for COMSOL MCP."""

    client: ClientSpec
    path: Path
    # missing: no configuration file. unparseable: the file cannot be read as
    # its format. not_configured: no COMSOL MCP entry. current: the entry
    # already is the one entry point. legacy: the entry needs the edit.
    # unrecognized: an entry was found but its shape is not one this module
    # edits.
    state: str
    entry: EntryView | None = None
    detail: str = ""


@dataclass(frozen=True)
class MigrationPlan:
    """The edit that brings one entry to the one entry point."""

    client: ClientSpec
    path: Path
    before: EntryView
    after: EntryView
    # ``command``, ``args``, ``env_removed:<name>``, ``env_added:<name>``.
    changes: tuple[str, ...]


@dataclass(frozen=True)
class ApplyResult:
    """One applied edit and the backup that can undo it."""

    client_key: str
    path: Path
    backup_path: Path
    before_sha256: str
    after_sha256: str
    applied_at: str
    changes: tuple[str, ...]


def default_paths(home: Path | None = None) -> dict[str, Path]:
    """Return the configuration path of each known client under ``home``."""
    root = Path(home) if home is not None else Path.home()
    return {spec.key: root / spec.relative for spec in CLIENTS}


def _is_comsol_entry(entry: Mapping[str, Any]) -> bool:
    command = str(entry.get("command") or "")
    basename = command.replace("\\", "/").rsplit("/", 1)[-1].lower()
    args = entry.get("args") or []
    env = entry.get("env")
    if isinstance(env, Mapping) and any(str(key).startswith("COMSOL_MCP_") for key in env):
        return True
    if basename.startswith("comsol-mcp-shim"):
        return True
    return basename.startswith("python") and any("comsol_mcp.server" in str(arg) for arg in args)


def _view(name: str, entry: Mapping[str, Any]) -> EntryView:
    command = entry.get("command")
    if not isinstance(command, str) or not command:
        raise ClientConfigError("entry_unrecognized", f"entry {name!r} has no command")
    args = entry.get("args") or []
    if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        raise ClientConfigError("entry_unrecognized", f"entry {name!r} has args that are not text")
    env = entry.get("env") or {}
    if not isinstance(env, Mapping) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in env.items()
    ):
        raise ClientConfigError(
            "entry_unrecognized", f"entry {name!r} has env values that are not text"
        )
    return EntryView(
        name=name,
        command=command,
        args=tuple(args),
        env=tuple(sorted(env.items())),
    )


def _same_path(left: str, right: str) -> bool:
    return os.path.normcase(os.path.normpath(left)) == os.path.normcase(os.path.normpath(right))


def target_entry(before: EntryView, *, shim_path: str, settings_path: str) -> EntryView:
    """Return what one entry is as the one entry point.

    The command names the launcher, the args are empty, the two variables
    the settings document replaces are gone, and the settings path is
    present. Every other environment variable stays as it is.
    """
    kept = [(key, value) for key, value in before.env if key not in REMOVED_ENV]
    if not any(key == SETTINGS_ENV for key, _ in kept):
        kept.append((SETTINGS_ENV, str(settings_path)))
    return EntryView(
        name=before.name,
        command=str(shim_path),
        args=(),
        env=tuple(sorted(kept)),
    )


def is_current(view: EntryView, after: EntryView) -> bool:
    """Return whether one entry already is the one entry point.

    The command names the same file when the paths differ only in separators
    or in case on a case-insensitive filesystem.
    """
    return (
        _same_path(view.command, after.command)
        and view.args == after.args
        and view.env == after.env
    )


def plan_changes(before: EntryView, after: EntryView) -> tuple[str, ...]:
    changes: list[str] = []
    if not _same_path(before.command, after.command):
        changes.append("command")
    if before.args != after.args:
        changes.append("args")
    before_env, after_env = before.env_dict, after.env_dict
    changes.extend(f"env_removed:{key}" for key in sorted(before_env.keys() - after_env.keys()))
    changes.extend(f"env_added:{key}" for key in sorted(after_env.keys() - before_env.keys()))
    changes.extend(
        f"env_changed:{key}"
        for key in sorted(before_env.keys() & after_env.keys())
        if before_env[key] != after_env[key]
    )
    return tuple(changes)


# ---------------------------------------------------------------------------
# Reading: every entry of the server table, as the format reports it
# ---------------------------------------------------------------------------


def _document_entries(spec: ClientSpec, text: str) -> dict[str, Mapping[str, Any]]:
    if spec.format == "toml":
        document = tomllib.loads(text)
        servers = document.get("mcp_servers")
        if not isinstance(servers, dict):
            return {}
        return {name: entry for name, entry in servers.items() if isinstance(entry, dict)}
    if spec.format == "json":
        node: Any = json.loads(text)
        for key in spec.section:
            if not isinstance(node, dict):
                return {}
            node = node.get(key)
        if not isinstance(node, dict):
            return {}
        return {name: entry for name, entry in node.items() if isinstance(entry, dict)}
    if spec.format == "yaml":
        return _yaml_entries(text)
    raise ClientConfigError("format_unknown", f"{spec.format!r} is not a known format")


def _yaml_entries(text: str) -> dict[str, Mapping[str, Any]]:
    """Every plugin item of a DSH patch file that holds a server ``config``."""
    data = yaml.safe_load(text)
    entries: dict[str, Mapping[str, Any]] = {}

    def visit(node: Any, depth: int) -> None:
        if depth > 4:
            return
        if isinstance(node, dict):
            config = node.get("config")
            if isinstance(config, dict) and node.get("id") is not None:
                entries[str(node["id"])] = config
            for value in node.values():
                visit(value, depth + 1)
        elif isinstance(node, list):
            for value in node:
                visit(value, depth + 1)

    visit(data, 0)
    return entries


def scan(
    *,
    shim_path: str,
    settings_path: str | Path,
    home: Path | None = None,
    specs: tuple[ClientSpec, ...] = CLIENTS,
    paths: Mapping[str, Path] | None = None,
) -> list[ClientStatus]:
    """Report the COMSOL MCP entry of each client.

    ``paths`` overrides the default location per client key, which is how
    tests and the preview point at copies.
    """
    defaults = default_paths(home)
    statuses: list[ClientStatus] = []
    for spec in specs:
        path = Path((paths or {}).get(spec.key) or defaults[spec.key])
        if not path.is_file():
            statuses.append(ClientStatus(spec, path, "missing"))
            continue
        try:
            text = path.read_bytes().decode("utf-8")
            entries = _document_entries(spec, text)
        except OSError, UnicodeDecodeError, ValueError, yaml.YAMLError, tomllib.TOMLDecodeError:
            statuses.append(
                ClientStatus(
                    spec, path, "unparseable", detail="the file is not valid " + spec.format
                )
            )
            continue
        found = {name: entry for name, entry in entries.items() if _is_comsol_entry(entry)}
        if not found:
            statuses.append(ClientStatus(spec, path, "not_configured"))
            continue
        if len(found) > 1:
            statuses.append(
                ClientStatus(spec, path, "unrecognized", detail="more than one COMSOL MCP entry")
            )
            continue
        name, entry = next(iter(found.items()))
        try:
            view = _view(name, entry)
        except ClientConfigError as error:
            statuses.append(ClientStatus(spec, path, "unrecognized", detail=str(error)))
            continue
        after = target_entry(view, shim_path=shim_path, settings_path=str(settings_path))
        if is_current(view, after):
            statuses.append(ClientStatus(spec, path, "current", entry=view))
        else:
            statuses.append(ClientStatus(spec, path, "legacy", entry=view))
    return statuses


def plan(
    status: ClientStatus, *, shim_path: str, settings_path: str | Path
) -> MigrationPlan | None:
    """Return the edit for one ``legacy`` entry, or ``None`` for any other state."""
    if status.state != "legacy" or status.entry is None:
        return None
    after = target_entry(status.entry, shim_path=shim_path, settings_path=str(settings_path))
    return MigrationPlan(
        client=status.client,
        path=status.path,
        before=status.entry,
        after=after,
        changes=plan_changes(status.entry, after),
    )


# ---------------------------------------------------------------------------
# Editing: textual edits that leave every other byte as it is
# ---------------------------------------------------------------------------


def _line_ending(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    return "\n" if line.endswith("\n") else ""


def _toml_string(value: str) -> str:
    """One TOML string: a literal string keeps Windows backslashes readable."""
    if "'" not in value and not any(ord(character) < 32 for character in value):
        return f"'{value}'"
    return json.dumps(value, ensure_ascii=False)


def _yaml_string(value: str) -> str:
    # A JSON string is a valid YAML double-quoted scalar.
    return json.dumps(value, ensure_ascii=False)


def _parsed(text: str, spec: ClientSpec) -> Any:
    if spec.format == "toml":
        return tomllib.loads(text)
    if spec.format == "json":
        return json.loads(text)
    return yaml.safe_load(text)


def _entry_dict(after: EntryView) -> dict[str, Any]:
    return {"command": after.command, "args": list(after.args), "env": after.env_dict}


def _expected(document: Any, spec: ClientSpec, name: str, after: EntryView) -> Any:
    """Return the document as it must read after the edit."""
    copy = copy_module.deepcopy(document)
    if spec.format == "toml":
        table = copy["mcp_servers"]
    elif spec.format == "json":
        table = copy
        for key in spec.section:
            table = table[key]
    else:
        return _expected_yaml(document, name, after)
    entry = dict(table[name])
    entry["command"] = after.command
    # The edit empties an ``args`` key that exists and adds none.
    if "args" in entry:
        entry["args"] = list(after.args)
    entry["env"] = after.env_dict
    table[name] = entry
    return copy


def _expected_yaml(document: Any, name: str, after: EntryView) -> Any:
    copy = copy_module.deepcopy(document)

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("id") == name and isinstance(node.get("config"), dict):
                config = dict(node["config"])
                config["command"] = after.command
                if "args" in config:
                    config["args"] = list(after.args)
                config["env"] = after.env_dict
                node["config"] = config
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(copy)
    return copy


# --- TOML ------------------------------------------------------------------

_TOML_KEY = re.compile(r"""^(\s*)("(?:[^"\\]|\\.)*"|'[^']*'|[A-Za-z0-9_-]+)(\s*=)(.*?)(\r?\n)?$""")


def _toml_key(line: str) -> str | None:
    match = _TOML_KEY.match(line)
    if match is None:
        return None
    return match.group(2).strip("\"'")


def _toml_header_path(header: str) -> tuple[str, ...]:
    body = header.strip().split("#", 1)[0].strip()
    if not (body.startswith("[") and body.endswith("]")):
        return ()
    probe = tomllib.loads(body + "\n__probe__ = 0\n")
    path: list[str] = []
    node: Any = probe
    while isinstance(node, dict) and list(node) != ["__probe__"]:
        key = next(key for key in node if key != "__probe__")
        path.append(key)
        node = node[key]
    return tuple(path)


def _toml_edit(text: str, name: str, after: EntryView) -> str:
    lines = text.splitlines(keepends=True)
    tables: list[tuple[str, ...]] = []
    current: tuple[str, ...] = ()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and "=" not in stripped:
            current = _toml_header_path(stripped)
        tables.append(current)

    def block_of(table: tuple[str, ...]) -> range:
        # Every line of the table carries its path, so the first line that
        # carries it is the header. TOML forbids reopening a table, so the
        # lines of one table are contiguous.
        start = next(
            (index for index, owner in enumerate(tables) if owner == table),
            None,
        )
        if start is None:
            raise ClientConfigError("entry_unrecognized", f"the table {table!r} is not in the file")
        end = next(
            (index for index in range(start + 1, len(lines)) if tables[index] != table),
            len(lines),
        )
        return range(start, end)

    def set_value(index: int, key: str, value: str) -> None:
        match = _TOML_KEY.match(lines[index])
        if match is None:
            raise ClientConfigError("entry_unrecognized", f"the line for {key!r} is not a key line")
        ending = _line_ending(lines[index])
        lines[index] = f"{match.group(1)}{key} = {value}{ending}"

    main = block_of(("mcp_servers", name))
    key_lines: dict[str, int] = {}
    for index in main:
        key = _toml_key(lines[index])
        if key is not None:
            key_lines.setdefault(key, index)
    if "command" not in key_lines:
        raise ClientConfigError("entry_unrecognized", "the entry has no command")
    set_value(key_lines["command"], "command", _toml_string(after.command))
    if "args" in key_lines:
        set_value(key_lines["args"], "args", "[]")
    ending = next(
        (_line_ending(lines[index]) for index in main if _line_ending(lines[index])), "\n"
    )
    if "env" in key_lines:
        # An inline table: write every kept variable into it.
        body = ", ".join(f"{key} = {_toml_string(value)}" for key, value in after.env)
        set_value(key_lines["env"], "env", "{ " + body + " }" if body else "{}")
        return "".join(lines)

    env_table = ("mcp_servers", name, "env")
    env_headers = [index for index, owner in enumerate(tables) if owner == env_table]
    if not env_headers:
        # No env table: start one directly after the entry's own table.
        header = lines[main[0]]
        indent = header[: len(header) - len(header.lstrip())]
        block = [ending, f"{indent}[{'.'.join(env_table)}]{ending}"]
        block += [f"{key} = {_toml_string(value)}{ending}" for key, value in after.env]
        lines[main[-1] + 1 : main[-1] + 1] = block
        return "".join(lines)
    env = block_of(env_table)
    body = [lines[index] for index in list(env)[1:] if _toml_key(lines[index]) not in REMOVED_ENV]
    if not any(_toml_key(line) == SETTINGS_ENV for line in body):
        template = next(
            (match.group(1) for line in body if (match := _TOML_KEY.match(line))),
            "",
        )
        body.append(
            f"{template}{SETTINGS_ENV} = {_toml_string(after.env_dict[SETTINGS_ENV])}{ending}"
        )
    lines[env[0] : env[-1] + 1] = [lines[env[0]], *body]
    return "".join(lines)


def _toml_inline_edit(text: str, name: str, after: EntryView) -> str | None:
    """Edit the form ``name = { ... }`` inside the parent table, or return ``None``."""
    lines = text.splitlines(keepends=True)
    current: tuple[str, ...] = ()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and "=" not in stripped:
            current = _toml_header_path(stripped)
            continue
        match = _TOML_KEY.match(line)
        if (
            current == ("mcp_servers",)
            and match is not None
            and match.group(2).strip("\"'") == name
        ):
            # The inline table keeps its keys; an ``args`` key that exists is
            # emptied and none is added.
            original = tomllib.loads("__entry__ = " + match.group(4).strip() + chr(10))["__entry__"]
            members = [f"command = {_toml_string(after.command)}"]
            if "args" in original:
                members.append("args = []")
            body = ", ".join(f"{key} = {_toml_string(value)}" for key, value in after.env)
            members.append("env = { " + body + " }" if body else "env = {}")
            value = "{ " + ", ".join(members) + " }"
            ending = _line_ending(line)
            lines[index] = f"{match.group(1)}{name} = {value}{ending}"
            return "".join(lines)
    return None


# --- JSON ------------------------------------------------------------------


def _json_members(text: str, start: int) -> list[tuple[str, int, int, int]]:
    """Return ``(key, key_start, value_start, value_end)`` of each object member."""
    decoder = json.JSONDecoder()
    whitespace = " \t\r\n"

    def skip(index: int) -> int:
        while index < len(text) and text[index] in whitespace:
            index += 1
        return index

    if text[start] != "{":
        raise ClientConfigError("entry_unrecognized", "the entry is not a JSON object")
    index = skip(start + 1)
    members: list[tuple[str, int, int, int]] = []
    while index < len(text) and text[index] != "}":
        key_start = index
        key, index = decoder.raw_decode(text, index)
        index = skip(index)
        if text[index] != ":":
            raise ClientConfigError("entry_unrecognized", "a JSON member has no colon")
        value_start = skip(index + 1)
        _value, value_end = decoder.raw_decode(text, value_start)
        members.append((key, key_start, value_start, value_end))
        index = skip(value_end)
        if text[index] == ",":
            index = skip(index + 1)
    return members


def _json_span(text: str, keys: tuple[str, ...]) -> tuple[int, int]:
    """Return the character span of the object at one key path."""
    decoder = json.JSONDecoder()
    start = 0
    for key in keys:
        member = next(item for item in _json_members(text, start) if item[0] == key)
        start = member[2]
    _value, end = decoder.raw_decode(text, start)
    return start, end


def _json_indent(text: str, index: int) -> str:
    """Return the whitespace that precedes one position on its line."""
    line_start = text.rfind("\n", 0, index) + 1
    return text[line_start:index]


def _json_line_indent(text: str, index: int) -> str:
    """Return the whitespace that starts the line of one position."""
    line_start = text.rfind("\n", 0, index) + 1
    line = text[line_start : index + 1]
    return line[: len(line) - len(line.lstrip(" \t"))]


def _json_object_interior(
    text: str, container: tuple[int, int], members: tuple[tuple[str, str], ...]
) -> str:
    """Return the inside of an object that holds the given members only."""
    body = text[container[0] : container[1]]
    lines = [
        f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}" for key, value in members
    ]
    if "\n" not in body:
        return ", ".join(lines)
    newline = "\r\n" if "\r\n" in body else "\n"
    inner = _json_line_indent(text, container[0]) + "  "
    # The closing brace keeps its own line when it had one.
    before_brace = _json_indent(text, container[1] - 1)
    closing = before_brace if not before_brace.strip() else _json_line_indent(text, container[0])
    return newline + inner + ("," + newline + inner).join(lines) + newline + closing


def _json_edit(text: str, keys: tuple[str, ...], name: str, after: EntryView) -> str:
    section_start, _section_end = _json_span(text, keys)
    target = next(item for item in _json_members(text, section_start) if item[0] == name)
    entry = (target[2], target[3])
    entry_keys = {item[0] for item in _json_members(text, target[2])}
    newline = "\n"
    pretty = newline in text[target[2] : target[3]]
    edits: list[tuple[int, int, str]] = []

    def set_member(container: tuple[int, int], key: str, value: Any) -> None:
        start, end = container
        items = _json_members(text, start)
        value_text = json.dumps(value, ensure_ascii=False)
        found = next((item for item in items if item[0] == key), None)
        if found is not None:
            if json.loads(text[found[2] : found[3]]) == value:
                return
            edits.append((found[2], found[3], value_text))
            return
        closing = end - 1
        member = f"{json.dumps(key)}: {value_text}"
        if items:
            gap = ("," + newline + _json_indent(text, items[-1][1])) if pretty else ", "
            edits.append((closing, closing, gap + member))
        elif pretty:
            base = _json_indent(text, start)
            edits.append((closing, closing, newline + base + "  " + member + newline + base))
        else:
            edits.append((closing, closing, member))

    def remove_member(container: tuple[int, int], key: str) -> None:
        start, _end = container
        items = _json_members(text, start)
        position = next(index for index, item in enumerate(items) if item[0] == key)
        item = items[position]
        if len(items) == 1:
            edits.append((item[1], item[3], ""))
        elif position == 0:
            edits.append((item[1], items[1][1], ""))
        else:
            edits.append((items[position - 1][3], item[3], ""))

    set_member(entry, "command", after.command)
    if "args" in entry_keys:
        set_member(entry, "args", list(after.args))
    if "env" not in entry_keys:
        set_member(entry, "env", after.env_dict)
        return _apply_edits(text, edits)
    env_item = next(item for item in _json_members(text, target[2]) if item[0] == "env")
    env = (env_item[2], env_item[3])
    present = {item[0]: item for item in _json_members(text, env[0])}
    if not any(key in after.env_dict for key in present):
        # No variable of the object stays, so one edit replaces the whole inside.
        # Separate removals and additions left a comma before the first member.
        edits.append((env[0] + 1, env[1] - 1, _json_object_interior(text, env, after.env)))
        return _apply_edits(text, edits)
    for key in REMOVED_ENV:
        if key in present and key not in after.env_dict:
            remove_member(env, key)
    for key, value in after.env:
        if key in present:
            set_member(env, key, value)
        else:
            set_member(env, key, value)
    return _apply_edits(text, edits)


def _apply_edits(text: str, edits: list[tuple[int, int, str]]) -> str:
    """Apply disjoint edits from the end, so every index stays valid."""
    result = text
    for start, end, replacement in sorted(edits, key=lambda edit: edit[0], reverse=True):
        result = result[:start] + replacement + result[end:]
    return result


# --- YAML ------------------------------------------------------------------

_YAML_ID = re.compile(r"^(\s*)-?\s*id:\s*['\"]?(?P<id>[A-Za-z0-9_.-]+)['\"]?\s*(?:#.*)?$")


def _yaml_edit(text: str, name: str, after: EntryView) -> str:
    lines = text.splitlines(keepends=True)
    id_index = next(
        (
            index
            for index, line in enumerate(lines)
            if (match := _YAML_ID.match(line.rstrip("\r\n"))) and match.group("id") == name
        ),
        None,
    )
    if id_index is None:
        raise ClientConfigError("entry_unrecognized", f"no item with id {name!r}")

    def indent_of(line: str) -> int:
        return len(line) - len(line.lstrip())

    def is_ignored(line: str) -> bool:
        stripped = line.strip()
        return not stripped or stripped.startswith("#")

    def child_block(start: int, parent_indent: int) -> tuple[int, int]:
        """Return the line range of the children of the line at ``start``."""
        index = start + 1
        child_indent: int | None = None
        while index < len(lines):
            if is_ignored(lines[index]):
                index += 1
                continue
            indentation = indent_of(lines[index])
            if indentation <= parent_indent:
                break
            if child_indent is None:
                child_indent = indentation
            if indentation < child_indent:
                break
            index += 1
        return start + 1, index

    def child_key(block: tuple[int, int], key: str) -> int | None:
        for index in range(*block):
            if not is_ignored(lines[index]) and re.match(
                rf"\s*{re.escape(key)}:(\s|$)", lines[index]
            ):
                return index
        return None

    item_indent = indent_of(lines[id_index])
    config_index = child_key(child_block(id_index, item_indent), "config")
    if config_index is None:
        raise ClientConfigError("entry_unrecognized", f"item {name!r} has no config block")
    config_block = child_block(config_index, indent_of(lines[config_index]))
    command_index = child_key(config_block, "command")
    if command_index is None:
        raise ClientConfigError("entry_unrecognized", f"item {name!r} has no command")
    ending = _line_ending(lines[command_index])

    def set_scalar(index: int, key: str, value_text: str) -> None:
        lines[index] = lines[index][: indent_of(lines[index])] + f"{key}: {value_text}{ending}"

    set_scalar(command_index, "command", _yaml_string(after.command))
    args_index = child_key(config_block, "args")
    if args_index is not None:
        set_scalar(args_index, "args", "[]")
    env_index = child_key(config_block, "env")
    if env_index is None:
        anchor = args_index if args_index is not None else command_index
        indent = " " * indent_of(lines[anchor])
        block = [f"{indent}env:{ending}"]
        block += [f"{indent}  {key}: {_yaml_string(value)}{ending}" for key, value in after.env]
        lines[anchor + 1 : anchor + 1] = block
        return "".join(lines)
    env_indent = indent_of(lines[env_index])
    inline = lines[env_index].split(":", 1)[1].strip()
    if inline and not inline.startswith("#") and inline != "{}":
        # A flow mapping: rewrite it (JSON is valid YAML).
        body = ", ".join(
            f"{json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}"
            for key, value in after.env
        )
        set_scalar(env_index, "env", "{" + body + "}")
        return "".join(lines)
    if inline == "{}":
        set_scalar(env_index, "env", "")
    env_block = child_block(env_index, env_indent)
    removed = re.compile(rf"\s*(?:{'|'.join(REMOVED_ENV)}):")
    body = [lines[index] for index in range(*env_block) if not removed.match(lines[index])]
    if not any(re.match(rf"\s*{SETTINGS_ENV}:", line) for line in body):
        position = len(body)
        while position > 0 and is_ignored(body[position - 1]):
            position -= 1
        indent = next(
            (line[: indent_of(line)] for line in body if not is_ignored(line)),
            " " * (env_indent + 2),
        )
        body.insert(
            position,
            f"{indent}{SETTINGS_ENV}: {_yaml_string(after.env_dict[SETTINGS_ENV])}{ending}",
        )
    lines[env_block[0] : env_block[1]] = body
    return "".join(lines)


def rewrite(text: str, spec: ClientSpec, name: str, after: EntryView) -> str:
    """Return the edited text, or raise ``edit_refused`` when the check fails."""
    document = _parsed(text, spec)
    if spec.format == "toml":
        edited = _toml_inline_edit(text, name, after)
        if edited is None:
            edited = _toml_edit(text, name, after)
    elif spec.format == "json":
        edited = _json_edit(text, spec.section, name, after)
    else:
        edited = _yaml_edit(text, name, after)
    try:
        actual = _parsed(edited, spec)
    except (ValueError, yaml.YAMLError, tomllib.TOMLDecodeError) as error:
        raise ClientConfigError(
            "edit_refused", f"the edited file does not parse: {error}"
        ) from error
    if actual != _expected(document, spec, name, after):
        raise ClientConfigError(
            "edit_refused",
            "the edited file differs from the plan outside the COMSOL MCP entry",
        )
    return edited


# ---------------------------------------------------------------------------
# Apply and restore
# ---------------------------------------------------------------------------


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _backup_path(path: Path, moment: float) -> Path:
    """Return a backup path beside the file that no earlier backup uses."""
    stem = f"{path.name}{BACKUP_SUFFIX}{time.strftime('%Y%m%d-%H%M%S', time.gmtime(moment))}"
    candidate = path.with_name(stem)
    counter = 2
    while candidate.exists() or _record_path(candidate).exists():
        candidate = path.with_name(f"{stem}-{counter}")
        counter += 1
    return candidate


def _write_atomic(path: Path, payload: bytes) -> None:
    """Replace one file with complete bytes written beside it first."""
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise ClientConfigError("write_failed", f"cannot write {path}: {error}") from error


def _record_path(backup: Path) -> Path:
    return backup.with_name(backup.name + RECORD_SUFFIX)


def _result_dict(result: ApplyResult) -> dict[str, Any]:
    return {
        "schema_name": "comsol_mcp.client_config_change",
        "schema_version": "1.0.0",
        "client_key": result.client_key,
        "path": str(result.path),
        "backup_path": str(result.backup_path),
        "before_sha256": result.before_sha256,
        "after_sha256": result.after_sha256,
        "applied_at": result.applied_at,
        "changes": list(result.changes),
    }


def _view_in_file(spec: ClientSpec, text: str, name: str) -> EntryView:
    entry = _document_entries(spec, text).get(name)
    if entry is None or not _is_comsol_entry(entry):
        raise ClientConfigError("file_changed", "the COMSOL MCP entry is no longer in the file")
    return _view(name, entry)


def apply(plan: MigrationPlan, *, now: float | None = None) -> ApplyResult:
    """Write the planned edit after a backup copy of the current file."""
    try:
        raw = plan.path.read_bytes()
    except OSError as error:
        raise ClientConfigError("read_failed", f"cannot read {plan.path}: {error}") from error
    try:
        text = raw.decode("utf-8")
        if _view_in_file(plan.client, text, plan.before.name) != plan.before:
            raise ClientConfigError(
                "file_changed", "the entry changed since the plan was made; scan again"
            )
        edited = rewrite(text, plan.client, plan.before.name, plan.after).encode("utf-8")
    except UnicodeDecodeError as error:
        raise ClientConfigError("unparseable", f"{plan.path} is not UTF-8") from error
    moment = now if now is not None else time.time()
    backup = _backup_path(plan.path, moment)
    result = ApplyResult(
        client_key=plan.client.key,
        path=plan.path,
        backup_path=backup,
        before_sha256=_sha256(raw),
        after_sha256=_sha256(edited),
        applied_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment)),
        changes=plan.changes,
    )
    try:
        with backup.open("xb") as handle:
            handle.write(raw)
    except OSError as error:
        raise ClientConfigError("backup_failed", f"cannot write {backup}: {error}") from error
    _write_atomic(plan.path, edited)
    _write_atomic(_record_path(backup), json.dumps(_result_dict(result), indent=2).encode("utf-8"))
    return result


def history(path: Path) -> list[ApplyResult]:
    """Return every applied edit that still has its backup, newest first."""
    records: list[ApplyResult] = []
    for record in sorted(path.parent.glob(path.name + BACKUP_SUFFIX + "*" + RECORD_SUFFIX)):
        try:
            document = json.loads(record.read_text(encoding="utf-8"))
            backup = Path(document["backup_path"])
            if (
                document.get("schema_name") != "comsol_mcp.client_config_change"
                or not backup.is_file()
            ):
                continue
            records.append(
                ApplyResult(
                    client_key=str(document["client_key"]),
                    path=Path(document["path"]),
                    backup_path=backup,
                    before_sha256=str(document["before_sha256"]),
                    after_sha256=str(document["after_sha256"]),
                    applied_at=str(document["applied_at"]),
                    changes=tuple(document.get("changes") or ()),
                )
            )
        except OSError, ValueError, KeyError, TypeError:
            continue
    records.sort(key=lambda item: item.applied_at, reverse=True)
    return records


def rollback(record: ApplyResult, *, keep_backup: bool = True) -> ApplyResult:
    """Restore the bytes a backup holds, only if the file is still as written."""
    try:
        current = record.path.read_bytes()
        before = record.backup_path.read_bytes()
    except OSError as error:
        raise ClientConfigError("read_failed", str(error)) from error
    if _sha256(current) != record.after_sha256:
        raise ClientConfigError(
            "changed_since_apply",
            "the file changed after the edit; restore the backup by hand if that is intended",
        )
    if _sha256(before) != record.before_sha256:
        raise ClientConfigError("backup_damaged", "the backup no longer holds the original bytes")
    _write_atomic(record.path, before)
    if not keep_backup:
        record.backup_path.unlink(missing_ok=True)
        _record_path(record.backup_path).unlink(missing_ok=True)
    return record


def preview_text(plan: MigrationPlan) -> str:
    """Return one line per planned change, for a log or a dialog."""
    lines = [f"{plan.client.label}: {plan.path}"]
    before, after = plan.before, plan.after
    for change in plan.changes:
        kind, _, key = change.partition(":")
        if kind == "command":
            lines.append(f"  command: {before.command} -> {after.command}")
        elif kind == "args":
            lines.append(f"  args: {list(before.args)} -> {list(after.args)}")
        elif kind == "env_removed":
            lines.append(f"  env - {key}: {before.env_dict.get(key, '')}")
        elif kind == "env_added":
            lines.append(f"  env + {key}: {after.env_dict.get(key, '')}")
        else:
            lines.append(
                f"  env ~ {key}: {before.env_dict.get(key, '')} -> {after.env_dict.get(key, '')}"
            )
    return "\n".join(lines)


__all__ = [
    "BACKUP_SUFFIX",
    "CLIENTS",
    "REMOVED_ENV",
    "SETTINGS_ENV",
    "ApplyResult",
    "ClientConfigError",
    "ClientSpec",
    "ClientStatus",
    "EntryView",
    "MigrationPlan",
    "apply",
    "default_paths",
    "history",
    "is_current",
    "plan",
    "plan_changes",
    "preview_text",
    "rewrite",
    "rollback",
    "scan",
    "target_entry",
]
