"""Client configuration migration (settings_gui.client_config), without Tk.

Every case works on copies in a temporary home. The shapes follow the real
configuration files of the four clients, with private paths replaced.
"""

from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path

import pytest
import yaml

from settings_gui import client_config
from settings_gui.client_config import (
    ClientConfigError,
    default_paths,
)

OLD_SHIM = r"D:\old\comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe"
NEW_SHIM = r"D:\launcher\comsol-mcp-shim-0.8.3-windows-x86_64-gnu.exe"
SETTINGS = r"D:\comsol_runtime\settings.json"
PYTHON = r"D:\envs\python.exe"
# The same paths as TOML basic strings and YAML single-quoted scalars.
PYTHON_TOML = PYTHON.replace("\\", "\\\\")
OLD_SHIM_TOML = OLD_SHIM.replace("\\", "\\\\")
SETTINGS_TOML = SETTINGS.replace("\\", "\\\\")

CODEX = f"""# Codex configuration
model = "gpt-5"
approval_policy = "on-request"

[mcp_servers.comsol]
command = '{OLD_SHIM}'
args = []
cwd = 'D:\\comsol_runtime'

[mcp_servers.comsol.env]
# the launch binding the 0.8.2 setup needed
COMSOL_MCP_DISCOVERY_MANIFEST = 'D:\\comsol_runtime\\shim-discovery.json'
COMSOL_MCP_SHIM_CHILD = '["{PYTHON_TOML}", "-m", "comsol_mcp.server"]'
COMSOL_MCP_SETTINGS_PATH = '{SETTINGS}'
PATH = 'C:\\Windows'
PROCESSOR_ARCHITECTURE = "AMD64"

[mcp_servers.other]
command = 'node'
args = ['server.js']
"""

ZCODE = {
    "mcp": {
        "servers": {
            "comsol": {
                "type": "stdio",
                "command": OLD_SHIM,
                "args": [],
                "cwd": "D:\\comsol_runtime",
                "env": {
                    "COMSOL_MCP_DISCOVERY_MANIFEST": "D:\\comsol_runtime\\shim-discovery.json",
                    "COMSOL_MCP_SETTINGS_PATH": SETTINGS,
                    "COMSOL_MCP_SHIM_CHILD": json.dumps([PYTHON, "-m", "comsol_mcp.server"]),
                    "PATH": "C:\\Windows",
                },
            },
            "origin": {"command": "node", "args": ["origin.js"]},
        }
    },
    "plugins": {"enabled": ["word"]},
}

CLAUDE_PYTHON = {
    "numStartups": 3,
    "mcpServers": {
        "comsol": {
            "command": PYTHON,
            "args": ["-m", "comsol_mcp.server"],
            "env": {"COMSOL_MCP_SETTINGS_PATH": SETTINGS, "PATH": "C:\\Windows"},
        },
        "word": {"command": "node", "args": ["word.js"]},
    },
}

DSH = """- insert:
    - id: system-monitor
      name: '@local/dsh-system-monitor'
      config:
        command: 'node'
        cwd: 'C:\\monitor'
        env: {}
        toolCallTimeoutMs: 30000
    # dsh-comsol-bridge native compat layer. One connection only; do NOT add a
    # dsh-mcp-client comsol entry alongside it.
    - id: comsol-bridge
      name: '@local/dsh-comsol-bridge'
      config:
        command: 'D:\\old\\comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe'
        args: []
        cwd: 'D:\\comsol_runtime'
        env:
          COMSOL_MCP_SETTINGS_PATH: 'D:\\comsol_runtime\\settings.json'
          COMSOL_MCP_DISCOVERY_MANIFEST: 'D:\\comsol_runtime\\shim-discovery.json'
          COMSOL_MCP_SHIM_CHILD: '["D:\\\\condaenvs\\\\python.exe", "-m", "comsol_mcp.server"]'
        pollIntervalMs: 15000
        toolCallTimeoutMs: 600000
"""


def _home(tmp_path: Path, files: dict[str, str | dict]) -> Path:
    for key, content in files.items():
        path = default_paths(tmp_path)[key]
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
        else:
            path.write_text(content, encoding="utf-8", newline="")
    return tmp_path


def _statuses(home: Path) -> list[client_config.ClientStatus]:
    return client_config.scan(home=home, shim_path=NEW_SHIM, settings_path=SETTINGS)


def _one(home: Path, key: str) -> client_config.ClientStatus:
    return next(status for status in _statuses(home) if status.client.key == key)


def _apply(status: client_config.ClientStatus) -> client_config.ApplyResult:
    plan = client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS)
    assert plan is not None, status.state
    return client_config.apply(plan, now=1_800_000_000)


def test_default_paths_name_each_client_once():
    paths = default_paths(Path("X:/home"))
    assert sorted(paths) == ["claude_code", "codex", "dsh", "zcode"]
    assert paths["codex"] == Path("X:/home/.codex/config.toml")
    assert paths["dsh"] == Path("X:/home/.dsh/profiles/web/cordis.patch.yml")


def test_a_client_without_a_configuration_file_is_missing(tmp_path: Path):
    statuses = _statuses(tmp_path)
    assert {status.client.key: status.state for status in statuses} == {
        "codex": "missing",
        "claude_code": "missing",
        "zcode": "missing",
        "dsh": "missing",
    }


def test_a_file_without_the_entry_is_not_configured(tmp_path: Path):
    home = _home(tmp_path, {"codex": 'model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "node"\n'})
    status = _one(home, "codex")
    assert (status.state, status.entry) == ("not_configured", None)
    assert client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS) is None


def test_a_file_that_does_not_parse_is_reported_and_never_planned(tmp_path: Path):
    home = _home(tmp_path, {"codex": "model = \n", "zcode": "{not json", "dsh": "- a: [b\n"})
    for key in ("codex", "zcode", "dsh"):
        status = _one(home, key)
        assert status.state == "unparseable", key
        assert client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS) is None


def test_more_than_one_entry_is_not_edited(tmp_path: Path):
    document = json.loads(json.dumps(ZCODE))
    document["mcp"]["servers"]["comsol-two"] = dict(document["mcp"]["servers"]["comsol"])
    home = _home(tmp_path, {"zcode": document})
    status = _one(home, "zcode")
    assert status.state == "unrecognized"
    assert "more than one" in status.detail


def test_the_entry_is_found_by_its_command_its_arguments_or_its_environment(tmp_path: Path):
    assert client_config._is_comsol_entry({"command": OLD_SHIM})
    assert client_config._is_comsol_entry(
        {"command": "python.exe", "args": ["-m", "comsol_mcp.server"]}
    )
    assert client_config._is_comsol_entry(
        {"command": "x", "env": {"COMSOL_MCP_SETTINGS_PATH": "s"}}
    )
    assert not client_config._is_comsol_entry({"command": "node", "args": ["server.js"]})


@pytest.mark.parametrize(
    ("key", "content"),
    [("codex", CODEX), ("zcode", ZCODE), ("claude_code", CLAUDE_PYTHON), ("dsh", DSH)],
    ids=["codex", "zcode", "claude_code", "dsh"],
)
def test_each_legacy_entry_becomes_the_one_entry_point(tmp_path: Path, key: str, content):
    home = _home(tmp_path, {key: content})
    path = default_paths(home)[key]
    original = path.read_bytes()
    status = _one(home, key)
    assert status.state == "legacy"
    plan = client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS)
    assert plan is not None
    assert "command" in plan.changes or key == "claude_code"
    result = _apply(status)

    # The entry now names the launcher and the settings path only.
    after = _one(home, key)
    assert after.state == "current", after
    entry = after.entry
    assert entry is not None
    assert entry.command == NEW_SHIM
    assert entry.args == ()
    # Every other environment variable stays; the two replaced ones are gone.
    kept = {key for key in status.entry.env_dict if key not in client_config.REMOVED_ENV}
    assert set(entry.env_dict) == kept | {"COMSOL_MCP_SETTINGS_PATH"}, entry.env_dict
    assert entry.env_dict["COMSOL_MCP_SETTINGS_PATH"] == SETTINGS
    if "PATH" in kept:
        assert entry.env_dict["PATH"] == "C:\\Windows"

    # The backup holds the original bytes, and a record names the change.
    assert result.backup_path.read_bytes() == original
    assert result.before_sha256 != result.after_sha256
    assert result.changes == plan.changes
    assert client_config.history(path) == [result]
    # Planning again finds nothing to do.
    assert client_config.plan(after, shim_path=NEW_SHIM, settings_path=SETTINGS) is None


def test_the_codex_edit_keeps_every_other_line_and_the_comments(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    _apply(_one(home, "codex"))
    text = path.read_text(encoding="utf-8")
    document = tomllib.loads(text)
    assert document["model"] == "gpt-5"
    assert document["mcp_servers"]["other"] == {"command": "node", "args": ["server.js"]}
    entry = document["mcp_servers"]["comsol"]
    assert entry["command"] == NEW_SHIM
    assert entry["args"] == []
    assert entry["cwd"] == "D:\\comsol_runtime"
    assert entry["env"] == {
        "COMSOL_MCP_SETTINGS_PATH": "D:\\comsol_runtime\\settings.json",
        "PATH": "C:\\Windows",
        "PROCESSOR_ARCHITECTURE": "AMD64",
    }
    # Comment lines and the blank lines of the untouched part stay.
    for line in (
        "# Codex configuration",
        "# the launch binding the 0.8.2 setup needed",
        "[mcp_servers.comsol.env]",
        'PROCESSOR_ARCHITECTURE = "AMD64"',
    ):
        assert line in text.splitlines(), line
    removed = [
        line
        for line in text.splitlines()
        if line.startswith(("COMSOL_MCP_DISCOVERY_MANIFEST", "COMSOL_MCP_SHIM_CHILD"))
    ]
    assert removed == []
    # The new command is a literal string, so backslashes stay readable.
    assert f"command = '{NEW_SHIM}'" in text


def test_the_codex_edit_preserves_the_line_endings(tmp_path: Path):
    crlf = CODEX.replace("\n", "\r\n")
    home = _home(tmp_path, {"codex": crlf})
    path = default_paths(home)["codex"]
    _apply(_one(home, "codex"))
    text = path.read_text(encoding="utf-8", newline="")
    assert text.count("\r\n") == text.count("\n"), "every line still ends with CRLF"


def test_the_dsh_edit_keeps_the_comments_and_the_neighbouring_item(tmp_path: Path):
    home = _home(tmp_path, {"dsh": DSH})
    path = default_paths(home)["dsh"]
    _apply(_one(home, "dsh"))
    text = path.read_text(encoding="utf-8")
    document = yaml.safe_load(text)
    first, second = document[0]["insert"]
    assert first["id"] == "system-monitor" and first["config"]["env"] == {}
    assert second["id"] == "comsol-bridge"
    assert second["config"]["command"] == NEW_SHIM
    assert second["config"]["args"] == []
    assert second["config"]["cwd"] == "D:\\comsol_runtime"
    assert second["config"]["pollIntervalMs"] == 15000
    assert second["config"]["env"] == {
        "COMSOL_MCP_SETTINGS_PATH": "D:\\comsol_runtime\\settings.json",
    }
    assert "# dsh-comsol-bridge native compat layer" in text
    assert "dsh-mcp-client comsol entry alongside it." in text
    assert "COMSOL_MCP_DISCOVERY_MANIFEST" not in text
    assert "COMSOL_MCP_SHIM_CHILD" not in text


def test_the_json_edits_reformat_nothing_but_the_edited_values(tmp_path: Path):
    compact = json.dumps(ZCODE, separators=(",", ":"), ensure_ascii=False)
    home = _home(tmp_path, {"zcode": compact})
    path = default_paths(home)["zcode"]
    _apply(_one(home, "zcode"))
    text = path.read_text(encoding="utf-8")
    assert json.loads(text)["mcp"]["servers"]["origin"] == {
        "command": "node",
        "args": ["origin.js"],
    }
    assert "\n" not in text, "a compact file stays compact"
    assert '"COMSOL_MCP_DISCOVERY_MANIFEST"' not in text
    # A member that was not edited keeps its original spelling.
    assert '"COMSOL_MCP_SETTINGS_PATH":"D:\\\\comsol_runtime\\\\settings.json"' in text

    pretty = json.dumps(ZCODE, indent=4, ensure_ascii=False) + "\n"
    home = _home(tmp_path / "pretty", {"zcode": pretty})
    path = default_paths(home)["zcode"]
    _apply(_one(home, "zcode"))
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[0] == "{" and lines[1] == '    "mcp": {', "the untouched indentation stays"
    expected_command = " " * 16 + json.dumps("command") + ": " + json.dumps(NEW_SHIM)
    assert any(line.rstrip(",") == expected_command for line in lines), (
        "the edited value takes the indentation of its line"
    )


JSON_OLD_KEYS = {
    "COMSOL_MCP_DISCOVERY_MANIFEST": "C:/old/shim-discovery.json",
    "COMSOL_MCP_SHIM_CHILD": json.dumps([PYTHON, "-m", "comsol_mcp.server"]),
}


def _json_entry_document(key: str, env: dict) -> dict:
    entry = {"command": PYTHON, "args": ["-m", "comsol_mcp.server"], "env": env}
    if key == "claude_code":
        return {"mcpServers": {"other": {"command": "node", "args": ["x.js"]}, "comsol": entry}}
    return {"mcp": {"servers": {"comsol": entry, "origin": {"command": "uvx", "args": ["o"]}}}}


def _json_layouts(document: dict) -> dict[str, bytes]:
    pretty = json.dumps(document, indent=2, ensure_ascii=False)
    return {
        "pretty": pretty.encode("utf-8"),
        "crlf": "\r\n".join(pretty.splitlines()).encode("utf-8"),
        "compact": json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
    }


def _write_json_entry(home: Path, key: str, payload: bytes) -> Path:
    path = default_paths(home)[key]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path


def _assert_json_entry(document: dict, key: str, env: dict) -> None:
    entry = {"command": NEW_SHIM, "args": [], "env": env}
    if key == "claude_code":
        assert document["mcpServers"]["comsol"] == entry
        assert document["mcpServers"]["other"] == {"command": "node", "args": ["x.js"]}
    else:
        assert document["mcp"]["servers"]["comsol"] == entry
        assert document["mcp"]["servers"]["origin"] == {"command": "uvx", "args": ["o"]}


@pytest.mark.parametrize(
    ("key", "env"),
    [
        (
            "claude_code",
            {"COMSOL_MCP_DISCOVERY_MANIFEST": JSON_OLD_KEYS["COMSOL_MCP_DISCOVERY_MANIFEST"]},
        ),
        ("claude_code", {"COMSOL_MCP_SHIM_CHILD": JSON_OLD_KEYS["COMSOL_MCP_SHIM_CHILD"]}),
        ("zcode", dict(JSON_OLD_KEYS)),
        ("claude_code", {}),
    ],
    ids=[
        "claude-one-old-key",
        "claude-the-other-old-key",
        "zcode-both-old-keys",
        "claude-empty-env",
    ],
)
@pytest.mark.parametrize("layout", ["pretty", "crlf", "compact"])
def test_an_environment_that_keeps_no_variable_is_rewritten_as_a_whole(
    tmp_path: Path, key: str, env: dict, layout: str
):
    home = tmp_path / layout
    payload = _json_layouts(_json_entry_document(key, env))[layout]
    path = _write_json_entry(home, key, payload)

    _apply(_one(home, key))

    migrated = path.read_bytes()
    _assert_json_entry(json.loads(migrated), key, {"COMSOL_MCP_SETTINGS_PATH": SETTINGS})
    # The layout stays: a compact file stays on one line, a CRLF file keeps CRLF.
    assert (b"\n" not in migrated) == (layout == "compact")
    if layout == "crlf":
        assert migrated.count(b"\r\n") == migrated.count(b"\n")
    # A second migration finds nothing to do and changes no byte.
    after = _one(home, key)
    assert after.state == "current"
    assert client_config.plan(after, shim_path=NEW_SHIM, settings_path=SETTINGS) is None
    assert path.read_bytes() == migrated


@pytest.mark.parametrize(
    "old_keys",
    [["COMSOL_MCP_DISCOVERY_MANIFEST"], list(JSON_OLD_KEYS)],
    ids=["one-old-key", "both-old-keys"],
)
@pytest.mark.parametrize("key", ["claude_code", "zcode"])
def test_an_unrelated_variable_stays_while_the_old_keys_go(tmp_path: Path, key: str, old_keys):
    env = {"PATH": "C:\\Windows", **{name: JSON_OLD_KEYS[name] for name in old_keys}}
    for layout, payload in _json_layouts(_json_entry_document(key, env)).items():
        home = tmp_path / key / layout
        path = _write_json_entry(home, key, payload)

        _apply(_one(home, key))

        text = path.read_text(encoding="utf-8", newline="")
        _assert_json_entry(
            json.loads(text), key, {"PATH": "C:\\Windows", "COMSOL_MCP_SETTINGS_PATH": SETTINGS}
        )
        # The unrelated member keeps its original spelling; the old keys are gone.
        assert '"PATH"' in text and json.dumps("C:\\Windows") in text
        assert all(name not in text for name in old_keys)


def test_an_entry_without_args_or_env_gets_what_it_needs(tmp_path: Path):
    document = {"mcpServers": {"comsol": {"command": OLD_SHIM}}}
    home = _home(tmp_path, {"claude_code": document})
    _apply(_one(home, "claude_code"))
    status = _one(home, "claude_code")
    assert status.state == "current"
    assert status.entry is not None
    assert status.entry.command == NEW_SHIM
    assert status.entry.args == ()
    assert status.entry.env_dict == {"COMSOL_MCP_SETTINGS_PATH": SETTINGS}


def test_the_codex_inline_forms_are_edited(tmp_path: Path):
    inline_env = f"""[mcp_servers.comsol]
command = '{OLD_SHIM}'
args = []
env = {{ COMSOL_MCP_SETTINGS_PATH = "{SETTINGS_TOML}", COMSOL_MCP_SHIM_CHILD = "x" }}
"""
    home = _home(tmp_path / "inline-env", {"codex": inline_env})
    _apply(_one(home, "codex"))
    entry = tomllib.loads(default_paths(home)["codex"].read_text(encoding="utf-8"))["mcp_servers"][
        "comsol"
    ]
    assert entry == {
        "command": NEW_SHIM,
        "args": [],
        "env": {"COMSOL_MCP_SETTINGS_PATH": SETTINGS},
    }

    inline_entry = f"""[mcp_servers]
other = {{ command = "node" }}
comsol = {{ command = "{OLD_SHIM_TOML}", args = [], env = {{ COMSOL_MCP_SHIM_CHILD = "x" }} }}
"""
    home = _home(tmp_path / "inline-entry", {"codex": inline_entry})
    _apply(_one(home, "codex"))
    servers = tomllib.loads(default_paths(home)["codex"].read_text(encoding="utf-8"))["mcp_servers"]
    assert servers["other"] == {"command": "node"}
    assert servers["comsol"] == {
        "command": NEW_SHIM,
        "args": [],
        "env": {"COMSOL_MCP_SETTINGS_PATH": SETTINGS},
    }


def test_a_missing_codex_env_table_is_created_after_the_entry(tmp_path: Path):
    text = f"""[mcp_servers.comsol]
command = '{OLD_SHIM}'

[mcp_servers.other]
command = "node"
"""
    home = _home(tmp_path, {"codex": text})
    path = default_paths(home)["codex"]
    _apply(_one(home, "codex"))
    servers = tomllib.loads(path.read_text(encoding="utf-8"))["mcp_servers"]
    assert servers["comsol"] == {
        "command": NEW_SHIM,
        "env": {"COMSOL_MCP_SETTINGS_PATH": SETTINGS},
    }
    assert servers["other"] == {"command": "node"}
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines.index("[mcp_servers.comsol.env]") < lines.index("[mcp_servers.other]")


def test_a_dsh_entry_without_env_gets_one(tmp_path: Path):
    text = f"""- insert:
    - id: comsol-bridge
      name: '@local/dsh-comsol-bridge'
      config:
        command: '{OLD_SHIM}'
        args: []
        cwd: 'D:\\comsol_runtime'
        env: {{}}
        pollIntervalMs: 15000
"""
    home = _home(tmp_path, {"dsh": text})
    path = default_paths(home)["dsh"]
    _apply(_one(home, "dsh"))
    config = yaml.safe_load(path.read_text(encoding="utf-8"))[0]["insert"][0]["config"]
    assert config["command"] == NEW_SHIM
    assert config["env"] == {"COMSOL_MCP_SETTINGS_PATH": SETTINGS}
    assert config["pollIntervalMs"] == 15000


def test_a_rollback_restores_the_original_bytes(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX, "zcode": ZCODE})
    codex, zcode = default_paths(home)["codex"], default_paths(home)["zcode"]
    originals = {path: path.read_bytes() for path in (codex, zcode)}
    results = [_apply(_one(home, key)) for key in ("codex", "zcode")]
    assert all(path.read_bytes() != original for path, original in originals.items())
    for result in results:
        client_config.rollback(result)
    assert {path: path.read_bytes() for path in originals} == originals
    # The backup and its record stay for a second look, and the entry is legacy again.
    assert all(result.backup_path.is_file() for result in results)
    assert _one(home, "codex").state == "legacy"
    # The same record cannot be restored twice: the file is no longer as written.
    with pytest.raises(ClientConfigError) as error:
        client_config.rollback(results[0])
    assert error.value.reason_code == "changed_since_apply"
    # A fresh edit can be restored without keeping its backup.
    again = _apply(_one(home, "codex"))
    client_config.rollback(again, keep_backup=False)
    assert not again.backup_path.exists()
    assert codex.read_bytes() == originals[codex]
    assert [record for record in client_config.history(codex)] == [results[0]]


def test_a_rollback_refuses_when_the_file_changed_after_the_edit(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    result = _apply(_one(home, "codex"))
    edited = path.read_bytes()
    path.write_bytes(edited + b"\n# a later edit by the user\n")
    with pytest.raises(ClientConfigError) as error:
        client_config.rollback(result)
    assert error.value.reason_code == "changed_since_apply"
    assert path.read_bytes() == edited + b"\n# a later edit by the user\n"


def test_a_rollback_refuses_a_damaged_backup(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    result = _apply(_one(home, "codex"))
    result.backup_path.write_bytes(b"damaged")
    with pytest.raises(ClientConfigError) as error:
        client_config.rollback(result)
    assert error.value.reason_code == "backup_damaged"
    assert (
        tomllib.loads(path.read_text(encoding="utf-8"))["mcp_servers"]["comsol"]["command"]
        == NEW_SHIM
    )


def test_apply_refuses_when_the_entry_changed_since_the_plan(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    status = _one(home, "codex")
    plan = client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS)
    assert plan is not None
    path.write_text(CODEX.replace("args = []", "args = ['changed']"), encoding="utf-8")
    with pytest.raises(ClientConfigError) as error:
        client_config.apply(plan)
    assert error.value.reason_code == "file_changed"
    assert list(path.parent.glob("*comsol-mcp-backup*")) == [], "no backup without an edit"


def test_an_edit_that_would_not_parse_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    original = path.read_bytes()
    monkeypatch.setattr(
        client_config, "_toml_edit", lambda text, name, after: text + "\nbroken = [\n"
    )
    status = _one(home, "codex")
    with pytest.raises(ClientConfigError) as error:
        _apply(status)
    assert error.value.reason_code == "edit_refused"
    assert path.read_bytes() == original
    assert list(path.parent.glob("*comsol-mcp-backup*")) == []


def test_an_edit_that_reaches_outside_the_entry_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    original = path.read_bytes()
    real_edit = client_config._toml_edit

    def careless(text: str, name: str, after):
        return real_edit(text, name, after).replace("command = 'node'", "command = 'other'")

    monkeypatch.setattr(client_config, "_toml_edit", careless)
    with pytest.raises(ClientConfigError) as error:
        _apply(_one(home, "codex"))
    assert error.value.reason_code == "edit_refused"
    assert path.read_bytes() == original


def test_the_preview_names_every_planned_change(tmp_path: Path):
    home = _home(tmp_path, {"claude_code": CLAUDE_PYTHON})
    status = _one(home, "claude_code")
    plan = client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS)
    assert plan is not None
    # The Python entry carries neither replaced variable.
    assert plan.changes == ("command", "args")
    text = client_config.preview_text(plan)
    assert "Claude Code" in text
    assert f"command: {PYTHON} -> {NEW_SHIM}" in text
    assert "args: ['-m', 'comsol_mcp.server'] -> []" in text
    assert "env + COMSOL_MCP_SETTINGS_PATH" not in text

    # The Codex entry shows both removed variables.
    home = _home(tmp_path, {"codex": CODEX})
    status = _one(home, "codex")
    plan = client_config.plan(status, shim_path=NEW_SHIM, settings_path=SETTINGS)
    assert plan is not None
    assert plan.changes == (
        "command",
        "env_removed:COMSOL_MCP_DISCOVERY_MANIFEST",
        "env_removed:COMSOL_MCP_SHIM_CHILD",
    )
    text = client_config.preview_text(plan)
    assert "Codex CLI" in text
    assert "env - COMSOL_MCP_DISCOVERY_MANIFEST" in text
    assert "env - COMSOL_MCP_SHIM_CHILD" in text


def test_the_history_is_newest_first(tmp_path: Path):
    home = _home(tmp_path, {"codex": CODEX})
    path = default_paths(home)["codex"]
    first = _apply(_one(home, "codex"))
    client_config.rollback(first)
    second = client_config.apply(
        client_config.plan(_one(home, "codex"), shim_path=NEW_SHIM, settings_path=SETTINGS),
        now=1_800_000_500,
    )
    history = client_config.history(path)
    assert [record.applied_at for record in history] == [second.applied_at, first.applied_at]


def _codex_status_in_another_spelling(tmp_path: Path):
    """The status of a Codex entry whose launcher is named with forward
    slashes and in upper case, as Windows accepts it."""
    text = f"""[mcp_servers.comsol]
command = '{OLD_SHIM}'
env = {{ COMSOL_MCP_SETTINGS_PATH = "{SETTINGS_TOML}" }}
"""
    home = _home(tmp_path, {"codex": text})
    forward = OLD_SHIM.replace("\\", "/").upper()
    status = next(
        item
        for item in client_config.scan(home=home, shim_path=forward, settings_path=SETTINGS)
        if item.client.key == "codex"
    )
    return forward, status


@pytest.mark.skipif(os.name != "nt", reason="Windows folds path spelling; POSIX does not")
def test_the_same_launcher_path_in_another_spelling_is_current(tmp_path: Path):
    forward, status = _codex_status_in_another_spelling(tmp_path)
    assert status.state == "current"
    assert client_config.plan(status, shim_path=forward, settings_path=SETTINGS) is None


@pytest.mark.skipif(os.name == "nt", reason="POSIX keeps case and both separators distinct")
def test_another_spelling_is_another_file_on_posix(tmp_path: Path):
    """On POSIX a path in another case is another file, so the entry is not
    the launcher the user selected."""
    forward, status = _codex_status_in_another_spelling(tmp_path)
    assert status.state == "legacy"
    assert client_config.plan(status, shim_path=forward, settings_path=SETTINGS) is not None


def test_a_boolean_key_elsewhere_in_the_file_is_not_a_difference(tmp_path: Path):
    """YAML reads a bare ``false`` key as a boolean. The check must not report
    that as a difference, or it would refuse every file that holds one."""
    text = f"""- insert:
    - id: models
      name: '@local/dsh-models'
      config:
        providers:
          goodapi:
            models:
              - name: gpt-5
                reasoningEfforts:
                  false: low
    - id: comsol-bridge
      name: '@local/dsh-comsol-bridge'
      config:
        command: '{OLD_SHIM}'
        args: []
        env:
          COMSOL_MCP_SETTINGS_PATH: '{SETTINGS}'
          COMSOL_MCP_SHIM_CHILD: 'x'
"""
    home = _home(tmp_path, {"dsh": text})
    path = default_paths(home)["dsh"]
    _apply(_one(home, "dsh"))
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    efforts = document[0]["insert"][0]["config"]["providers"]["goodapi"]["models"][0][
        "reasoningEfforts"
    ]
    assert efforts == {False: "low"}, "the boolean key is still a boolean"
    assert document[0]["insert"][1]["config"]["env"] == {"COMSOL_MCP_SETTINGS_PATH": SETTINGS}
    assert "false: low" in path.read_text(encoding="utf-8")
