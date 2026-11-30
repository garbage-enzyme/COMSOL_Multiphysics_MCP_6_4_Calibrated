"""Real-Tk scenarios for the 0.8.3 MCP Connection additions.

Each scenario runs in its own process, like the scenarios in ``test_app``.
Network access, the release lookup, the manifest generation, and every file
edit are replaced by stand-ins; the scenarios drive the real buttons.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from settings_gui.tests.test_app import (  # noqa: F401 - the fixtures build the window
    FakeStore,
    QuietDialogs,
    _application,
    _transport_button,
    _verified_check,
)

pytestmark = pytest.mark.skipif(
    os.name != "nt" and not os.environ.get("DISPLAY"),
    reason="Real Tk tests require an X display on POSIX; run with xvfb-run",
)

SHA = "b" * 64
ASSET = "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe"


def _pump_until(predicate, root, timeout: float = 10.0) -> None:
    """Run the Tk event loop until ``predicate`` holds."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("the window did not reach the expected state in time")


def _patched(*, identity=None, download=None, manifest=None, generate=None, check=None):
    """Replace every transport function these scenarios do not want to run for real."""
    import settings_gui.transport as transport_module

    names = ("release_identity", "download_launcher", "manifest_state", "refresh_manifest")
    original = {name: getattr(transport_module, name) for name in names}
    original["observe_hosts"] = transport_module.observe_hosts
    original["check_shim_binary"] = transport_module.check_shim_binary
    transport_module.observe_hosts = lambda *_args, **_kwargs: transport_module.HostObservation()
    transport_module.check_shim_binary = check or (
        lambda path, expected, **_kwargs: transport_module.BinaryCheck(
            True,
            "verified",
            path=str(path),
            sha256=(expected or "").strip().lower(),
            version=transport_module.host_admission.EXPECTED_SHIM_VERSION,
            platform="x86_64-pc-windows-gnu",
        )
    )
    if identity is not None:
        transport_module.release_identity = lambda *_args, **_kwargs: identity
    if download is not None:
        transport_module.download_launcher = download
    if manifest is not None:
        transport_module.manifest_state = manifest
    if generate is not None:
        transport_module.refresh_manifest = generate
    return transport_module, original


def _restore(transport_module, original) -> None:
    for name, value in original.items():
        setattr(transport_module, name, value)


def _shim_document(runtime: Path | None = None) -> dict:
    from comsol_mcp.settings import default_settings_document

    document = default_settings_document()
    document["transport"] = "shim"
    document["runtime"]["directory"] = str(runtime or "D:/mcp_tests/transport083-runtime")
    document["shim_binary"] = {
        "path": str(Path(sys.executable)),
        "sha256": "a" * 64,
        "version": "0.8.2-dev",
        "platform": "x86_64-pc-windows-msvc",
        "source": {
            "kind": None,
            "repository": None,
            "tag": None,
            "asset": None,
            "digest": None,
            "verified_at": None,
        },
    }
    return document


def _verified_identity(from_cache: bool = False):
    import settings_gui.transport as transport_module
    from comsol_mcp import release_source

    asset = release_source.ReleaseAsset(ASSET, 10, f"sha256:{SHA}", "https://x/a")
    return transport_module.ReleaseIdentity(
        "verified",
        "verified",
        "verified",
        tag="v0.8.2",
        asset_name=ASSET,
        released_sha256=SHA,
        asset_size=10,
        file_sha256=SHA,
        from_cache=from_cache,
        asset=asset,
        provenance={
            "kind": "github_release",
            "repository": release_source.PROJECT_REPOSITORY,
            "tag": "v0.8.2",
            "asset": ASSET,
            "digest": SHA,
            "verified_at": "2026-11-30T00:00:00Z",
        },
    )


EXPECTED_VERSION = None  # filled by _expected_version() below


def _expected_version() -> str:
    import settings_gui.transport as transport_module

    return str(transport_module.host_admission.EXPECTED_SHIM_VERSION)


def _verified_text(controller) -> str:
    return controller.text(
        "Verified. SHA-256, version and platform match. Version: {version} ({platform})"
    ).format(version=_expected_version(), platform="x86_64-pc-windows-gnu")


def _trust_text(controller, tag: str, asset: str, when: str) -> str:
    return controller.text(
        "SHA-256 source: GitHub release {tag} ({asset}), verified {time}."
    ).format(tag=tag, asset=asset, time=when)


def _scenario_release_verified_then_switch() -> None:
    module, original = _patched(identity=_verified_identity())
    try:
        root, app, controller, store = _application(_shim_document())
        try:
            app._shim_sha256_var.set("")
            _transport_button(app, controller, "Get from GitHub release").invoke()
            verified = controller.text(
                "Verified against GitHub release {tag}: this file is {asset}."
            ).format(tag="v0.8.2", asset=ASSET)
            _pump_until(lambda: str(app._shim_check_label.cget("text")) == verified, root)
            assert app._shim_sha256_var.get() == SHA, "the released digest fills the field"
            assert str(app._trust_label.cget("text")) == _trust_text(
                controller, "v0.8.2", ASSET, "2026-11-30T00:00:00Z"
            )
            assert str(app._download_button.cget("state")) == "disabled"
            assert store.saved == [], "a lookup writes nothing"
            # The confirmation records where the verified SHA-256 came from.
            _transport_button(app, controller, "Confirm transport switch").invoke()
            assert len(store.saved) == 1
            saved = store.saved[0]
            assert saved["shim_binary"]["sha256"] == SHA
            source = saved["shim_binary"]["source"]
            assert source["kind"] == "github_release" and source["asset"] == ASSET
            assert source["digest"] == SHA
            assert source["verified_at"] != "2026-11-30T00:00:00Z"
            # The interpreter of this window is recorded for the launcher.
            assert saved["python"]["executable"] == sys.executable
            from settings_gui.model import get_value

            assert get_value(controller.model.document, "python.executable") == sys.executable
            # The label now reads the saved document.
            assert str(app._trust_label.cget("text")) == _trust_text(
                controller, "v0.8.2", ASSET, source["verified_at"]
            )
        finally:
            app.close()
    finally:
        _restore(module, original)


def _scenario_release_offline_keeps_the_selection() -> None:
    import settings_gui.transport as transport_module

    offline = transport_module.ReleaseIdentity(
        "unavailable", "network_error", "cannot reach GitHub"
    )
    module, original = _patched(identity=offline)
    try:
        root, app, controller, store = _application(_shim_document())
        try:
            _transport_button(app, controller, "Get from GitHub release").invoke()
            offline_text = controller.text("Nothing can be verified: {detail}").format(
                detail="cannot reach GitHub"
            )
            _pump_until(lambda: str(app._shim_check_label.cget("text")) == offline_text, root)
            assert app._shim_sha256_var.get() == "a" * 64, "the entered SHA-256 stays"
            assert str(app._download_button.cget("state")) == "disabled"
            assert str(app._trust_label.cget("text")) == controller.text(
                "SHA-256 source: not recorded."
            )
            # The entered SHA-256 still verifies by hand and saves as manual.
            _transport_button(app, controller, "Confirm transport switch").invoke()
            assert store.saved[0]["shim_binary"]["source"]["kind"] == "manual"
        finally:
            app.close()
    finally:
        _restore(module, original)


def _scenario_release_download_fills_the_launcher(tmp: Path) -> None:
    import settings_gui.transport as transport_module
    from comsol_mcp import release_source

    asset = release_source.ReleaseAsset(ASSET, 10, f"sha256:{SHA}", "https://x/a")
    missing = transport_module.ReleaseIdentity(
        "missing",
        "file_missing",
        "no file",
        tag="v0.8.2",
        asset_name=ASSET,
        released_sha256=SHA,
        asset=asset,
    )
    downloaded = tmp / "runtime" / "launcher" / ASSET

    def download(identity, runtime_dir, **_options):
        assert identity is missing
        target = Path(runtime_dir) / "launcher" / ASSET
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"MZ downloaded")
        return target

    module, original = _patched(identity=missing, download=download)
    try:
        root, app, controller, store = _application(_shim_document(tmp / "runtime"))
        try:
            app._shim_path_var.set("")
            _transport_button(app, controller, "Get from GitHub release").invoke()
            _pump_until(lambda: str(app._download_button.cget("state")) == "normal", root)
            assert str(app._shim_check_label.cget("text")) == controller.text(
                "No launcher file at {path}. The release {tag} provides {asset}."
            ).format(path=controller.text("(empty)"), tag="v0.8.2", asset=ASSET)
            assert not downloaded.exists(), "a lookup never downloads"
            _transport_button(app, controller, "Download").invoke()
            _pump_until(lambda: app._shim_path_var.get() == str(downloaded), root)
            _pump_until(
                lambda: str(app._shim_check_label.cget("text")) == _verified_text(controller), root
            )
            assert downloaded.read_bytes() == b"MZ downloaded"
            assert app._shim_sha256_var.get() == SHA
            assert str(app._trust_label.cget("text")).startswith(
                _trust_text(controller, "v0.8.2", ASSET, "")[:40]
            )
            _transport_button(app, controller, "Confirm transport switch").invoke()
            source = store.saved[0]["shim_binary"]["source"]
            assert source["kind"] == "github_release"
            assert source["asset"] == ASSET and source["digest"] == SHA
            assert store.saved[0]["shim_binary"]["path"] == str(downloaded)
        finally:
            app.close()
    finally:
        _restore(module, original)


def _scenario_manifest_is_generated_on_request() -> None:
    import settings_gui.transport as transport_module

    states = {"now": "stale"}
    cache = Path("D:/mcp_tests/transport083-runtime/shim-discovery.json")

    def manifest(document, runtime_dir=None, *, environ=None):
        problems = ("binding_changed:settings",) if states["now"] == "stale" else ()
        return transport_module.ManifestState(states["now"], cache, problems)

    def generate(document, runtime_dir=None, *, runner=None, environ=None):
        states["now"] = "ready"
        return manifest(document, runtime_dir)

    module, original = _patched(manifest=manifest, generate=generate)
    try:
        root, app, controller, _store = _application(_shim_document())
        try:
            stale_text = controller.text(
                "Discovery manifest: out of date. It is generated again at the next start."
            )
            _pump_until(lambda: str(app._manifest_label.cget("text")) == stale_text, root)
            assert str(app._manifest_button.cget("state")) == "normal"
            _transport_button(app, controller, "Generate now").invoke()
            assert str(app._manifest_label.cget("text")) == controller.text(
                "Generating the discovery manifest..."
            )
            ready = controller.text("Discovery manifest: ready.")
            _pump_until(lambda: str(app._manifest_label.cget("text")) == ready, root)
            assert str(app._manifest_button.cget("state")) == "disabled"
        finally:
            app.close()
    finally:
        _restore(module, original)


def _scenario_client_dialog_applies_and_restores(tmp: Path) -> None:
    import settings_gui.client_config as config

    path = tmp / "config.toml"
    entry = config.EntryView(
        "comsol", "D:/old/shim.exe", (), (("COMSOL_MCP_SETTINGS_PATH", "D:/s.json"),)
    )
    after = config.EntryView(
        "comsol",
        str(Path(sys.executable)),
        (),
        (("COMSOL_MCP_SETTINGS_PATH", "D:/s.json"),),
    )
    status = config.ClientStatus(config.CLIENTS[0], path, "legacy", entry=entry)
    plan = config.MigrationPlan(config.CLIENTS[0], path, entry, after, ("command",))
    result = config.ApplyResult(
        "codex",
        path,
        tmp / "config.toml.bak",
        "1" * 64,
        "2" * 64,
        "2026-11-30T00:00:00Z",
        ("command",),
    )
    calls = {"apply": 0, "rollback": 0}
    config.scan = lambda **_kwargs: [status]
    config.plan = lambda item, **_kwargs: plan
    config.apply = lambda _plan, **_kwargs: (
        calls.__setitem__("apply", calls["apply"] + 1),
        result,
    )[1]
    config.history = lambda _path: [result] if calls["apply"] else []
    config.rollback = lambda record, **_kwargs: (
        calls.__setitem__("rollback", calls["rollback"] + 1),
        record,
    )[1]
    try:
        root, app, controller, store = _application(_shim_document())
        try:
            _transport_button(app, controller, "Update client configurations…").invoke()
            dialog = app.client_dialog
            assert dialog is not None and dialog.window.winfo_exists()
            view = dialog.view.get("1.0", "end")
            assert "Codex CLI — " + controller.text("Needs the update") in view
            assert "command: D:/old/shim.exe -> " + str(Path(sys.executable)) in view
            assert str(dialog.apply_button.cget("state")) == "normal"
            assert str(dialog.restore_button.cget("state")) == "disabled", "no backup yet"
            # Declining the confirmation changes nothing.
            controller.dialogs.confirm = lambda **_kwargs: False  # type: ignore[method-assign]
            dialog.apply()
            assert calls["apply"] == 0
            assert controller.text("Nothing was changed.") in str(dialog.status.cget("text"))
            controller.dialogs.confirm = lambda **_kwargs: True  # type: ignore[method-assign]
            dialog.apply()
            assert calls["apply"] == 1
            updated = controller.text(
                "Updated: {clients}. Each file has a backup copy beside it."
            ).format(clients="Codex CLI")
            # The result stays visible after the scan that follows it.
            assert str(dialog.status.cget("text")) == updated
            assert controller.restart_pending is True
            assert str(dialog.restore_button.cget("state")) == "normal"
            dialog.restore()
            assert calls["rollback"] == 1
            assert str(dialog.status.cget("text")) == controller.text(
                "Restored the backup of: {clients}."
            ).format(clients="Codex CLI")
            assert store.saved == [], "the dialog never writes settings"
            dialog.close()
            assert app.client_dialog is None
        finally:
            app.close()
    finally:
        for name in ("scan", "plan", "apply", "history", "rollback"):
            delattr(config, name)


def _run_tk_scenario(name: str, tmp: Path) -> None:
    completed = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "settings_gui.tests.test_app_transport083",
            "--tk-scenario",
            name,
            str(tmp),
        ],
        cwd=Path(__file__).resolve().parents[2],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert completed.returncode == 0, (
        f"Tk scenario {name!r} failed with exit code {completed.returncode}\n"
        f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
    )


def test_release_lookup_verifies_the_launcher_and_the_switch_records_it(tmp_path: Path) -> None:
    _run_tk_scenario("release-verified", tmp_path)


def test_release_lookup_offline_keeps_the_entered_digest(tmp_path: Path) -> None:
    _run_tk_scenario("release-offline", tmp_path)


def test_download_fills_the_launcher_and_records_the_release(tmp_path: Path) -> None:
    _run_tk_scenario("release-download", tmp_path)


def test_the_manifest_is_generated_on_request(tmp_path: Path) -> None:
    _run_tk_scenario("manifest-generate", tmp_path)


def test_the_client_dialog_applies_and_restores(tmp_path: Path) -> None:
    _run_tk_scenario("client-dialog", tmp_path)


_SCENARIOS = {
    "release-verified": _scenario_release_verified_then_switch,
    "release-offline": _scenario_release_offline_keeps_the_selection,
    "release-download": _scenario_release_download_fills_the_launcher,
    "manifest-generate": _scenario_manifest_is_generated_on_request,
    "client-dialog": _scenario_client_dialog_applies_and_restores,
}


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "--tk-scenario":
        raise SystemExit(
            "usage: python -m settings_gui.tests.test_app_transport083 --tk-scenario NAME DIR"
        )
    try:
        scenario = _SCENARIOS[sys.argv[2]]
    except KeyError as exc:
        raise SystemExit(f"unknown Tk scenario: {sys.argv[2]}") from exc
    import inspect

    if "tmp" in inspect.signature(scenario).parameters:
        scenario(Path(sys.argv[3]))
    else:
        scenario()
