"""Settings transport field tests (0.8.2 transport selector)."""

from __future__ import annotations

import json
import os

import pytest

from comsol_mcp.settings import (
    SETTINGS_VERSION,
    SettingsError,
    load_settings,
    load_settings_report,
    serialize_settings_document,
)

pytestmark = pytest.mark.usefixtures("_isolated_settings")


@pytest.fixture
def _isolated_settings(tmp_path, monkeypatch):
    settings = tmp_path / "settings.json"
    settings.write_text(
        json.dumps(
            {
                "schema_name": "comsol_mcp.settings",
                "schema_version": SETTINGS_VERSION,
                "profile": {"name": "core"},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("COMSOL_MCP_SETTINGS_PATH", str(settings))
    yield settings


def _write(document: dict, path) -> None:
    path.write_text(json.dumps(document), encoding="utf-8")


# A SHA-256 that records where it came from has the same shape as one that
# does not: one entry per field, each empty.
NO_SOURCE = {
    "kind": None,
    "repository": None,
    "tag": None,
    "asset": None,
    "digest": None,
    "verified_at": None,
}


def test_default_transport_is_python(_isolated_settings):
    assert load_settings()["transport"] == "python"


def test_default_shim_binary_is_empty(_isolated_settings):
    assert load_settings()["shim_binary"] == {
        "path": None,
        "sha256": None,
        "version": None,
        "platform": None,
        "source": NO_SOURCE,
    }


def test_default_python_executable_is_empty(_isolated_settings):
    assert load_settings()["python"] == {"executable": None}


def test_transport_python_round_trips(_isolated_settings):
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["transport"] = "python"
    _write(document, _isolated_settings)
    assert load_settings()["transport"] == "python"


PLATFORM = (
    "x86_64-pc-windows-msvc" if os.name == "nt" else "x86_64-unknown-linux-gnu"
)
RUNTIME_FIXTURE = (
    "D:/mcp_tests/runtime-fixture" if os.name == "nt" else "/srv/comsol-mcp/runtime-fixture"
)
VALID_BINARY = {
    "path": (
        "D:/shim/comsol-mcp-shim.exe" if os.name == "nt" else "/opt/shim/comsol-mcp-shim"
    ),
    "sha256": "a" * 64,
    "version": "0.8.2",
    "platform": PLATFORM,
}


def _shim_document(settings_path, **overrides) -> dict:
    path = settings_path
    document = json.loads(path.read_text(encoding="utf-8"))
    document["transport"] = "shim"
    document["runtime"] = {"directory": RUNTIME_FIXTURE}
    document["shim_binary"] = dict(VALID_BINARY)
    for key, value in overrides.items():
        if key == "runtime_directory":
            document["runtime"]["directory"] = value
        else:
            document["shim_binary"][key] = value
    return document


def test_transport_shim_with_valid_identity_round_trips(_isolated_settings):
    _write(_shim_document(_isolated_settings), _isolated_settings)
    loaded = load_settings()
    assert loaded["transport"] == "shim"
    # A document without a provenance loads with every provenance field empty.
    assert loaded["shim_binary"] == {**VALID_BINARY, "source": NO_SOURCE}


@pytest.mark.parametrize("missing", ["path", "sha256", "version", "platform"])
def test_transport_shim_requires_every_binary_field(_isolated_settings, missing):
    _write(_shim_document(_isolated_settings, **{missing: None}), _isolated_settings)
    with pytest.raises(SettingsError, match="shim.*requires") as error:
        load_settings()
    assert error.value.reason_code == "transport_setting_invalid"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version", "latest"),
        ("version", "0.8"),
        ("platform", "windows"),
        ("platform", "X86_64-PC-WINDOWS-MSVC"),
    ],
)
def test_transport_shim_rejects_malformed_identity(_isolated_settings, field, value):
    _write(_shim_document(_isolated_settings, **{field: value}), _isolated_settings)
    with pytest.raises(SettingsError, match="shim.*requires"):
        load_settings()
    report_document = _shim_document(_isolated_settings, **{field: value})
    report_document["transport"] = "python"
    _write(report_document, _isolated_settings)
    report = load_settings_report()
    assert any(error.get("path") == f"settings.shim_binary.{field}" for error in report["errors"])


@pytest.mark.parametrize(
    "directory",
    [
        pytest.param(
            "%PROGRAMDATA%/comsol_mcp/runtime",
            marks=pytest.mark.skipif(os.name != "nt", reason="Windows environment reference"),
        ),
        "~/runtime",
        " D:/runtime" if os.name == "nt" else " /srv/runtime",
        "relative/runtime",
    ],
)
def test_transport_shim_requires_a_literal_runtime_directory(_isolated_settings, directory):
    _write(_shim_document(_isolated_settings, runtime_directory=directory), _isolated_settings)
    with pytest.raises(SettingsError, match="runtime.directory") as error:
        load_settings()
    assert error.value.reason_code == "transport_setting_invalid"


def test_snapshot_validates_the_exact_bytes_it_hashes(_isolated_settings):
    import hashlib

    from comsol_mcp.settings import load_settings_snapshot, read_settings_digest

    _write(_shim_document(_isolated_settings), _isolated_settings)
    raw = _isolated_settings.read_bytes()
    snapshot = load_settings_snapshot()
    assert snapshot.raw == raw
    assert snapshot.sha256 == hashlib.sha256(raw).hexdigest()
    assert snapshot.settings["transport"] == "shim"
    assert snapshot.identity() == {"path": str(snapshot.location.path), "sha256": snapshot.sha256}
    assert read_settings_digest(snapshot.location.path) == snapshot.sha256
    _isolated_settings.write_text("{}", encoding="utf-8")
    assert read_settings_digest(snapshot.location.path) != snapshot.sha256


def test_transport_shim_without_binary_raises(_isolated_settings):
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["transport"] = "shim"
    _write(document, _isolated_settings)
    with pytest.raises(SettingsError, match="shim.*requires.*path.*sha256.*version.*platform"):
        load_settings()


def test_transport_shim_with_degraded_path_still_requires_identity(_isolated_settings):
    """A bad path degrades to None; the cross-field check then raises."""
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["transport"] = "shim"
    document["shim_binary"] = {**VALID_BINARY, "path": "relative/shim.exe"}
    _write(document, _isolated_settings)
    with pytest.raises(SettingsError, match="shim.*requires"):
        load_settings()


def test_transport_shim_with_degraded_sha256_still_requires_identity(_isolated_settings):
    """A bad sha256 degrades to None; the cross-field check then raises."""
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["transport"] = "shim"
    document["shim_binary"] = {**VALID_BINARY, "sha256": "xyz"}
    _write(document, _isolated_settings)
    with pytest.raises(SettingsError, match="shim.*requires"):
        load_settings()


def test_unknown_transport_degrades_to_python_with_reported_error(_isolated_settings):
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["transport"] = "grpc"
    _write(document, _isolated_settings)
    assert load_settings()["transport"] == "python"
    report = load_settings_report()
    assert any(error.get("path") == "settings.transport" for error in report["errors"])


def test_v130_settings_without_transport_stay_readable(_isolated_settings):
    document = json.loads(_isolated_settings.read_text(encoding="utf-8"))
    document["schema_version"] = "1.3.0"
    _write(document, _isolated_settings)
    loaded = load_settings()
    assert loaded["schema_version"] == SETTINGS_VERSION
    assert loaded["transport"] == "python"


def test_v140_settings_without_python_and_source_stay_readable(_isolated_settings):
    """A 1.4.0 shim document names neither the interpreter nor a provenance."""
    document = _shim_document(_isolated_settings)
    document["schema_version"] = "1.4.0"
    _write(document, _isolated_settings)
    loaded = load_settings()
    assert loaded["schema_version"] == SETTINGS_VERSION
    assert loaded["shim_binary"] == {**VALID_BINARY, "source": NO_SOURCE}
    assert loaded["python"] == {"executable": None}


PYTHON = (
    "D:/envs/comsol-mcp/python.exe" if os.name == "nt" else "/opt/envs/comsol-mcp/bin/python"
)
RELEASE_SOURCE = {
    "kind": "github_release",
    "repository": "owner/repository",
    "tag": "v0.8.2",
    "asset": "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe",
    "digest": "a" * 64,
    "verified_at": "2026-11-16T09:41:07+00:00",
}
MANUAL_SOURCE = {"kind": "manual", "digest": "a" * 64}


def _document_with_python_executable(settings_path, value) -> dict:
    document = json.loads(settings_path.read_text(encoding="utf-8"))
    document["python"] = {"executable": value}
    return document


def test_release_provenance_round_trips(_isolated_settings):
    document = _shim_document(_isolated_settings)
    document["shim_binary"]["source"] = dict(RELEASE_SOURCE)
    _write(document, _isolated_settings)
    assert load_settings()["shim_binary"] == {**VALID_BINARY, "source": RELEASE_SOURCE}


def test_manual_provenance_records_only_what_the_user_attested(_isolated_settings):
    document = _shim_document(_isolated_settings)
    document["shim_binary"]["source"] = dict(MANUAL_SOURCE)
    _write(document, _isolated_settings)
    assert load_settings()["shim_binary"]["source"] == {
        **MANUAL_SOURCE,
        "repository": None,
        "tag": None,
        "asset": None,
        "verified_at": None,
    }


@pytest.mark.parametrize(
    ("source", "reason_code"),
    [
        ("github_release", "settings_value_invalid"),
        ({"kind": "store"}, "settings_value_invalid"),
        ({"digest": "a" * 64}, "settings_value_invalid"),
        (
            {"kind": "github_release", "repository": "owner/repository", "asset": "shim.exe"},
            "settings_value_invalid",
        ),
        ({**RELEASE_SOURCE, "digest": "a" * 63}, "settings_value_invalid"),
        ({**RELEASE_SOURCE, "tag": "  "}, "settings_value_invalid"),
        ({**RELEASE_SOURCE, "tag": "v0.8.2\ninjected"}, "settings_value_invalid"),
        ({**RELEASE_SOURCE, "tag": "v" * 257}, "settings_value_invalid"),
        ({**RELEASE_SOURCE, "publisher": "someone"}, "settings_unknown_field"),
        ([], "settings_value_invalid"),
        (5, "settings_value_invalid"),
    ],
)
def test_invalid_provenance_is_reported_and_stays_empty(_isolated_settings, source, reason_code):
    document = _shim_document(_isolated_settings)
    document["shim_binary"]["source"] = source
    # The report needs a document that passes the cross-field transport rule.
    document["transport"] = "python"
    _write(document, _isolated_settings)
    report = load_settings_report()
    matching = [
        error for error in report["errors"] if error.get("path") == "settings.shim_binary.source"
    ]
    assert [error["reason_code"] for error in matching] == [reason_code]
    assert report["settings"]["shim_binary"]["source"] == NO_SOURCE


@pytest.mark.parametrize("declared", [None, {}, {"_comment": "added by hand"}])
def test_a_provenance_without_content_loads_with_every_field_empty(_isolated_settings, declared):
    document = _shim_document(_isolated_settings)
    document["shim_binary"]["source"] = declared
    _write(document, _isolated_settings)
    report = load_settings_report()
    assert report["errors"] == []
    assert report["settings"]["shim_binary"]["source"] == NO_SOURCE


def test_provenance_of_another_digest_is_cleared_and_reported(_isolated_settings):
    """The identity stays as selected; a provenance it does not match goes."""
    document = _shim_document(_isolated_settings)
    document["shim_binary"]["source"] = {**RELEASE_SOURCE, "digest": "b" * 64}
    _write(document, _isolated_settings)
    loaded = load_settings()
    assert loaded["shim_binary"] == {**VALID_BINARY, "source": NO_SOURCE}
    report = load_settings_report()
    assert [
        (error["path"], error["reason_code"])
        for error in report["errors"]
    ] == [("settings.shim_binary.source.digest", "settings_value_invalid")]
    with pytest.raises(SettingsError, match="invalid values"):
        serialize_settings_document(document)


def test_python_executable_round_trips_as_a_literal_path(_isolated_settings):
    _write(_document_with_python_executable(_isolated_settings, PYTHON), _isolated_settings)
    assert load_settings()["python"] == {"executable": PYTHON}


@pytest.mark.parametrize(
    "value",
    [
        "python",
        "envs/comsol-mcp/python.exe",
        "%LOCALAPPDATA%/envs/comsol-mcp/python.exe",
        "~/envs/comsol-mcp/bin/python",
        " D:/envs/comsol-mcp/python.exe",
        "D:/envs/comsol-mcp/python.exe\u0001",
        5,
        "",
    ],
)
def test_python_executable_that_the_launcher_cannot_use_stays_empty(_isolated_settings, value):
    _write(_document_with_python_executable(_isolated_settings, value), _isolated_settings)
    report = load_settings_report()
    assert [
        (error["path"], error["reason_code"])
        for error in report["errors"]
    ] == [("settings.python.executable", "settings_value_invalid")]
    assert report["settings"]["python"] == {"executable": None}


def test_unknown_python_field_is_reported(_isolated_settings):
    document = _document_with_python_executable(_isolated_settings, PYTHON)
    document["python"]["interpreter"] = "3.14"
    _write(document, _isolated_settings)
    report = load_settings_report()
    assert [
        (error["path"], error["reason_code"])
        for error in report["errors"]
    ] == [("settings.python.interpreter", "settings_unknown_field")]
    assert report["settings"]["python"] == {"executable": PYTHON}
