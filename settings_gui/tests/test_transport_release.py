"""Release identity and discovery manifest state (settings_gui.transport), no Tk, no network."""

from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from comsol_mcp import discovery_manifest, release_source
from comsol_mcp.settings import (
    SHIM_SOURCE_FIELDS,
    default_settings_document,
    normalize_settings_document,
)
from settings_gui import transport

PLATFORM = "x86_64-pc-windows-gnu"
ASSET = "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe"
PAYLOAD = b"MZ stand-in launcher for the release identity tests"
SHA = hashlib.sha256(PAYLOAD).hexdigest()
TAG_URL = (
    f"{release_source.API_ROOT}/repos/{release_source.PROJECT_REPOSITORY}/releases/tags/v0.8.2"
)


def release_document(*, digest: str | None = f"sha256:{SHA}", names: tuple[str, ...] = (ASSET,)):
    assets = [
        {
            "name": name,
            "size": len(PAYLOAD),
            "digest": digest,
            "browser_download_url": f"https://github.com/o/r/releases/download/v0.8.2/{name}",
        }
        for name in names
    ]
    return {
        "tag_name": "v0.8.2",
        "name": "alpha8.2",
        "draft": False,
        "prerelease": True,
        "assets": assets,
    }


class Response:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exception: object) -> bool:
        return False

    def read(self, limit: int = -1) -> bytes:
        chunk, self.payload = self.payload[:limit], self.payload[limit:]
        return chunk


def opener_for(*answers: object):
    remaining = list(answers)
    calls: list[str] = []

    def open(request, timeout=None):
        calls.append(request.full_url)
        answer = remaining.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    open.calls = calls  # type: ignore[attr-defined]
    return open


def json_response(document: object) -> Response:
    return Response(json.dumps(document).encode("utf-8"))


def shim_document(runtime: Path | None = None, interpreter: str | None = "D:/envs/python.exe"):
    document = default_settings_document()
    document["transport"] = "shim"
    document["runtime"]["directory"] = str(runtime or Path("X:/runtime-fixture"))
    document["python"] = {"executable": interpreter}
    return document


# --- release identity ------------------------------------------------------


def test_a_local_file_with_the_released_digest_is_verified_and_recorded(tmp_path: Path):
    program = tmp_path / ASSET
    program.write_bytes(PAYLOAD)
    opener = opener_for(json_response(release_document()))
    runtime = tmp_path / "runtime"
    identity = transport.release_identity(
        str(program), version="0.8.2", runtime_dir=runtime, platforms=(PLATFORM,), open_url=opener
    )
    assert identity.state == "verified" and identity.reason_code == "verified"
    assert identity.tag == "v0.8.2" and identity.asset_name == ASSET
    assert identity.released_sha256 == SHA == identity.file_sha256
    assert identity.from_cache is False
    assert identity.provenance == {
        "kind": "github_release",
        "repository": release_source.PROJECT_REPOSITORY,
        "tag": "v0.8.2",
        "asset": ASSET,
        "digest": SHA,
        "verified_at": identity.provenance["verified_at"],
    }
    assert opener.calls == [TAG_URL], "one anonymous read of the release by tag"
    # The metadata is kept beside the runtime for the next offline question.
    assert (runtime / transport.RELEASE_CACHE_FILE).is_file()
    assert release_source.load_release_cache(runtime / transport.RELEASE_CACHE_FILE) is not None


def test_another_file_is_a_mismatch_and_names_its_digest(tmp_path: Path):
    program = tmp_path / "other.exe"
    other = b"MZ something else that has another digest"
    program.write_bytes(other)
    identity = transport.release_identity(
        str(program),
        version="0.8.2",
        platforms=(PLATFORM,),
        open_url=opener_for(json_response(release_document())),
    )
    assert (identity.state, identity.reason_code) == ("mismatch", "sha256_mismatch")
    assert identity.file_sha256 == hashlib.sha256(other).hexdigest()
    assert identity.released_sha256 == SHA
    assert identity.provenance is None


@pytest.mark.parametrize("path_text", ["", "   ", "D:/absent/none.exe"])
def test_without_a_local_file_the_release_offers_its_asset(tmp_path: Path, path_text: str):
    identity = transport.release_identity(
        path_text,
        version="0.8.2",
        platforms=(PLATFORM,),
        open_url=opener_for(json_response(release_document())),
    )
    assert (identity.state, identity.reason_code) == ("missing", "file_missing")
    assert identity.asset_name == ASSET and ASSET in identity.detail
    assert identity.asset is not None and identity.asset.digest == f"sha256:{SHA}"


def test_offline_the_copy_in_the_runtime_directory_answers(tmp_path: Path):
    program = tmp_path / ASSET
    program.write_bytes(PAYLOAD)
    runtime = tmp_path / "runtime"
    offline = urllib.error.URLError("name resolution failed")
    without_copy = transport.release_identity(
        str(program),
        version="0.8.2",
        runtime_dir=runtime,
        platforms=(PLATFORM,),
        open_url=opener_for(offline),
    )
    assert (without_copy.state, without_copy.reason_code) == ("unavailable", "network_error")
    assert without_copy.from_cache is False

    transport.release_identity(
        str(program),
        version="0.8.2",
        runtime_dir=runtime,
        platforms=(PLATFORM,),
        open_url=opener_for(json_response(release_document())),
    )
    from_copy = transport.release_identity(
        str(program),
        version="0.8.2",
        runtime_dir=runtime,
        platforms=(PLATFORM,),
        open_url=opener_for(offline),
    )
    assert (from_copy.state, from_copy.from_cache) == ("verified", True)
    assert from_copy.provenance["digest"] == SHA


@pytest.mark.parametrize(
    ("answer", "reason_code"),
    [
        (
            json_response(release_document(names=("comsol_mcp-0.8.2-py3-none-any.whl",))),
            "asset_not_found",
        ),
        (json_response(release_document(digest=None)), "digest_missing"),
        (urllib.error.HTTPError(TAG_URL, 404, "Not Found", None, None), "release_not_found"),
    ],
)
def test_nothing_is_claimed_when_the_release_cannot_prove_the_file(
    tmp_path: Path, answer, reason_code
):
    program = tmp_path / ASSET
    program.write_bytes(PAYLOAD)
    identity = transport.release_identity(
        str(program), version="0.8.2", platforms=(PLATFORM,), open_url=opener_for(answer)
    )
    assert identity.state == "unavailable" and identity.reason_code == reason_code
    assert identity.provenance is None


def test_the_release_asset_is_found_for_a_platform_this_computer_runs(tmp_path: Path):
    """This computer reports an msvc triple first; the release is built for gnu."""
    opener = opener_for(json_response(release_document()))
    identity = transport.release_identity(
        "", version="0.8.2", platforms=("x86_64-pc-windows-msvc", PLATFORM), open_url=opener
    )
    assert identity.state == "missing" and identity.asset_name == ASSET


def test_a_download_goes_into_the_runtime_directory_only_when_offered(tmp_path: Path):
    opener = opener_for(json_response(release_document()), Response(PAYLOAD))
    runtime = tmp_path / "runtime"
    identity = transport.release_identity(
        "", version="0.8.2", runtime_dir=runtime, platforms=(PLATFORM,), open_url=opener
    )
    assert identity.state == "missing"
    assert opener.calls == [TAG_URL], "no download happened while asking"
    downloaded = transport.download_launcher(identity, runtime, open_url=opener)
    assert downloaded == runtime / "launcher" / ASSET
    assert downloaded.read_bytes() == PAYLOAD
    assert opener.calls[1].endswith(f"/download/v0.8.2/{ASSET}")

    # A tampered transfer is deleted and never published.
    runtime = tmp_path / "runtime-2"
    identity = transport.release_identity(
        "",
        version="0.8.2",
        runtime_dir=runtime,
        platforms=(PLATFORM,),
        open_url=opener_for(json_response(release_document())),
    )
    with pytest.raises(release_source.ReleaseSourceError) as error:
        transport.download_launcher(
            identity, runtime, open_url=opener_for(Response(b"x" * len(PAYLOAD)))
        )
    assert error.value.reason_code == "digest_mismatch"
    assert not (runtime / "launcher").exists() or list((runtime / "launcher").iterdir()) == []

    # Nothing is offered for an identity that has no asset to download.
    with pytest.raises(release_source.ReleaseSourceError) as refused:
        transport.download_launcher(
            transport.ReleaseIdentity("verified", "verified", ""), runtime, open_url=opener_for()
        )
    assert refused.value.reason_code == "download_not_offered"


# --- discovery manifest state ---------------------------------------------


def test_python_transport_needs_no_manifest(tmp_path: Path):
    document = default_settings_document()
    assert transport.manifest_state(document, tmp_path) == transport.ManifestState(
        "not_needed", None
    )
    assert transport.refresh_manifest(document, tmp_path).state == "not_needed"


def shim_state(runtime: Path, interpreter: str | None):
    return transport.manifest_state(shim_document(runtime, interpreter), runtime, environ={})


def test_without_a_cache_the_state_names_what_the_next_start_does(tmp_path: Path):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    assert shim_state(runtime, "D:/envs/python.exe") == transport.ManifestState(
        "missing", runtime / "shim-discovery.json"
    )
    assert shim_state(runtime, None).state == "cannot_generate"


def _manifest_probe(monkeypatch: pytest.MonkeyPatch, outcome: object) -> list[Path]:
    seen: list[Path] = []

    def load_manifest(path, environ=None):
        seen.append(Path(path))
        if isinstance(outcome, Exception):
            raise outcome
        return {}

    monkeypatch.setattr(discovery_manifest, "load_manifest", load_manifest)
    return seen


def test_a_cache_that_describes_this_startup_is_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    runtime = tmp_path / "runtime"
    cache = runtime / "shim-discovery.json"
    runtime.mkdir()
    cache.write_text("{}", encoding="utf-8")
    seen = _manifest_probe(monkeypatch, {})
    assert shim_state(runtime, "D:/envs/python.exe") == transport.ManifestState("ready", cache)
    assert seen == [cache]


def test_a_stale_or_damaged_cache_is_regenerated_at_the_next_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    runtime = tmp_path / "runtime"
    cache = runtime / "shim-discovery.json"
    runtime.mkdir()
    cache.write_text("{}", encoding="utf-8")
    _manifest_probe(
        monkeypatch, discovery_manifest.ManifestStaleError(["binding_changed:settings"])
    )
    assert shim_state(runtime, "D:/envs/python.exe") == transport.ManifestState(
        "stale", cache, ("binding_changed:settings",)
    )
    _manifest_probe(monkeypatch, ValueError("not a manifest"))
    assert shim_state(runtime, "D:/envs/python.exe").state == "stale"
    assert shim_state(runtime, "D:/envs/python.exe").problems[0].startswith("the file is damaged")
    # Without an interpreter nothing can regenerate it.
    assert shim_state(runtime, None).state == "cannot_generate"


def test_an_unresolved_runtime_directory_is_not_ready(tmp_path: Path):
    document = shim_document(None)
    del document["runtime"]["directory"]
    assert transport.manifest_state(document, None, environ={}) == transport.ManifestState(
        "cannot_generate", None, ("the runtime directory cannot be resolved",)
    )


def test_refresh_generates_the_cache_with_the_configured_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    runtime = tmp_path / "runtime"
    calls: list[list[str]] = []

    def runner(argv, **options):
        calls.append(list(argv))
        output = Path(argv[argv.index("--output") + 1])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("{}", encoding="utf-8")
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    _manifest_probe(monkeypatch, {})
    document = shim_document(runtime, "D:/envs/comsol-mcp/python.exe")
    state = transport.refresh_manifest(document, runtime, runner=runner, environ={})
    assert state == transport.ManifestState("ready", runtime / "shim-discovery.json")
    assert calls == [
        [
            "D:/envs/comsol-mcp/python.exe",
            "-m",
            "comsol_mcp.discovery_manifest",
            "generate",
            "--output",
            str(runtime / "shim-discovery.json"),
        ]
    ]
    # The same interpreter serves a document that carries it, and none other.
    document["python"]["executable"] = "D:/other/python.exe"
    calls.clear()
    transport.refresh_manifest(document, runtime, runner=runner, environ={})
    assert calls[0][0] == "D:/other/python.exe"


def test_a_failed_generation_is_reported_and_changes_no_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    _manifest_probe(monkeypatch, {})

    def failing(argv, **options):
        return SimpleNamespace(
            returncode=1, stderr="Traceback ...\nManifestCaptureError: boom", stdout=""
        )

    document = shim_document(runtime)
    state = transport.refresh_manifest(document, runtime, runner=failing, environ={})
    assert state.state == "failed"
    assert "ManifestCaptureError: boom" in state.problems[0]
    assert not (runtime / "shim-discovery.json").exists()

    def hanging(argv, **options):
        raise subprocess.TimeoutExpired(argv, 180)

    assert (
        transport.refresh_manifest(document, runtime, runner=hanging, environ={}).state == "failed"
    )
    document["python"]["executable"] = None
    assert (
        transport.refresh_manifest(document, runtime, runner=failing, environ={}).state
        == "cannot_generate"
    )


# --- the switch plan -------------------------------------------------------


def test_the_plan_fills_the_interpreter_and_records_a_verified_release(tmp_path: Path):
    # The validator reads paths as this platform does, so the files are named
    # under the test directory.
    shim = tmp_path / "launcher" / "comsol-mcp-shim.exe"
    interpreter = str(tmp_path / "envs" / "python.exe")
    other = str(tmp_path / "other" / "python.exe")
    document = default_settings_document()
    planned = transport.plan_switch(document, "shim", _verified(shim), interpreter=interpreter)
    assert planned["python"]["executable"] == interpreter
    document["python"] = {"executable": other}
    planned = transport.plan_switch(document, "shim", _verified(shim), interpreter=interpreter)
    assert planned["python"]["executable"] == other, "a named interpreter stays"
    # Python transport needs the interpreter as well: the launcher starts it.
    planned = transport.plan_switch(
        default_settings_document(), "python", None, interpreter=interpreter
    )
    assert planned["transport"] == "python"
    assert planned["python"]["executable"] == interpreter
    assert normalize_settings_document(planned)["errors"] == []


def test_the_plan_records_the_release_only_when_it_names_the_verified_digest(
    tmp_path: Path,
):
    verified = _verified(tmp_path / "launcher" / "comsol-mcp-shim.exe")
    release = {
        "kind": "github_release",
        "repository": "owner/repository",
        "tag": "v0.8.2",
        "asset": ASSET,
        "digest": "a" * 64,
        "verified_at": "ignored",
    }
    planned = transport.plan_switch(default_settings_document(), "shim", verified, source=release)
    source = planned["shim_binary"]["source"]
    assert source["kind"] == "github_release" and source["asset"] == ASSET
    assert source["digest"] == "a" * 64
    assert source["verified_at"] != "ignored", "the time of this confirmation is recorded"
    # A release record of another digest does not describe this selection.
    other = {**release, "digest": "b" * 64}
    planned = transport.plan_switch(default_settings_document(), "shim", verified, source=other)
    assert planned["shim_binary"]["source"]["kind"] == "manual"
    assert normalize_settings_document(planned)["errors"] == []


def test_a_downloaded_launcher_gets_the_record_of_its_release(tmp_path: Path):
    asset = release_source.ReleaseAsset(ASSET, len(PAYLOAD), f"sha256:{SHA}", "https://x/a")
    offered = transport.ReleaseIdentity(
        "missing",
        "file_missing",
        "no file",
        tag="v0.8.2",
        asset_name=ASSET,
        released_sha256=SHA,
        asset=asset,
    )
    record = transport.identity_provenance(offered)
    assert record == {
        "kind": "github_release",
        "repository": release_source.PROJECT_REPOSITORY,
        "tag": "v0.8.2",
        "asset": ASSET,
        "digest": SHA,
        "verified_at": record["verified_at"],
    }
    # The record is accepted by the settings validator beside its digest.
    document = default_settings_document()
    document["shim_binary"] = {
        "path": str(tmp_path / "launcher" / "comsol-mcp-shim.exe"),
        "sha256": SHA,
        "version": transport.host_admission.EXPECTED_SHIM_VERSION,
        "platform": PLATFORM,
        "source": record,
    }
    assert normalize_settings_document(document)["errors"] == []
    assert (
        transport.identity_provenance(
            transport.ReleaseIdentity("unavailable", "asset_not_found", "none")
        )
        is None
    )


def _verified(path: Path) -> transport.BinaryCheck:
    return transport.BinaryCheck(
        True,
        "verified",
        path=str(path),
        sha256="a" * 64,
        version=transport.host_admission.EXPECTED_SHIM_VERSION,
        platform=PLATFORM,
    )


def test_a_check_result_without_a_digest_verifies_nothing(tmp_path: Path):
    """A shim switch needs the digest the program was verified against."""
    unchecked = transport.BinaryCheck(
        True,
        "verified",
        path=str(tmp_path / "launcher" / "comsol-mcp-shim.exe"),
        sha256=None,
        version=transport.host_admission.EXPECTED_SHIM_VERSION,
        platform=PLATFORM,
    )
    with pytest.raises(transport.SwitchRefused) as error:
        transport.plan_switch(default_settings_document(), "shim", unchecked)
    assert (error.value.reason_code, error.value.detail) == ("binary_unverified", "sha256_missing")
    # A release record with extra keys contributes its fields only.
    source = {"kind": "github_release", "digest": "a" * 64, "tag": "v0.8.2", "extra": "x"}
    record = transport.verified_source("a" * 64, source)
    assert record["tag"] == "v0.8.2" and "extra" not in record
    assert set(record) == set(SHIM_SOURCE_FIELDS)
