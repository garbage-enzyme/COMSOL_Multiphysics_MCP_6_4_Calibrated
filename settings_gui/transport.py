"""MCP Connection tab logic: binary checks, host observation, and the switch.

Every function returns structured results with a stable ``reason_code``;
the Tk layer only renders them. Nothing here claims that a configured mode
is active: the active host is reported only from verified runtime evidence
(the host admission record and a process inventory), and every unreadable
observation is reported as UNKNOWN instead of "no host".
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from comsol_mcp import host_admission, release_source
from comsol_mcp.settings import (
    SETTINGS_PATH_ENV,
    SETTINGS_SCHEMA,
    SETTINGS_VERSION,
    SHIM_SOURCE_FIELDS,
    SettingsError,
    empty_shim_source,
    is_concrete_runtime_path,
    normalize_settings_document,
)

VERSION_LINE = re.compile(r"comsol-mcp-shim (\S+) \((\S+)\)")
_HEX64 = re.compile(r"[0-9a-f]{64}")
VERSION_TIMEOUT_SECONDS = 10
# Console scripts of this package that are never MCP hosts.
_NON_HOST_SCRIPTS = ("comsol-mcp-settings", "comsol-mcp-settings-gui")


@dataclass(frozen=True)
class BinaryCheck:
    """Outcome of verifying one standalone shim program."""

    ok: bool
    reason_code: str
    path: str = ""
    sha256: str | None = None
    version: str | None = None
    platform: str | None = None
    detail: str = ""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_shim_binary(
    path_text: str,
    expected_sha256: str,
    *,
    runner: Callable[..., Any] = subprocess.run,
    expected_version: str = host_admission.EXPECTED_SHIM_VERSION,
    platforms: tuple[str, ...] | None = None,
) -> BinaryCheck:
    """Verify path, published SHA-256, then the program's own identity.

    The file is hashed before it is executed, and only a file whose digest
    equals the published hash is run (``--version``). A program that does
    not report the exact ``comsol-mcp-shim <version> (<triple>)`` line, or
    whose version or platform differs from this package's expectation, is
    refused.
    """
    supported = expected_shim_platforms() if platforms is None else platforms
    raw = path_text.strip()
    expected = expected_sha256.strip().lower()
    if not raw:
        return BinaryCheck(False, "path_missing")
    path = Path(raw)
    if not path.is_absolute():
        return BinaryCheck(False, "path_relative", path=raw)
    if not path.is_file():
        return BinaryCheck(False, "file_not_found", path=raw)
    try:
        actual = _sha256_file(path)
    except OSError as exc:
        return BinaryCheck(False, "file_unreadable", path=raw, detail=str(exc))
    if _HEX64.fullmatch(expected) is None:
        return BinaryCheck(False, "sha256_missing", path=raw, sha256=actual)
    if actual != expected:
        return BinaryCheck(False, "sha256_mismatch", path=raw, sha256=actual)
    try:
        result = runner(  # noqa: S603 - the verified binary with a fixed argument
            [str(path), "--version"],
            capture_output=True,
            text=True,
            timeout=VERSION_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return BinaryCheck(False, "not_runnable", path=raw, sha256=actual, detail=str(exc))
    output = (result.stdout or "").strip()
    match = VERSION_LINE.fullmatch(output) if result.returncode == 0 else None
    if match is None:
        return BinaryCheck(
            False,
            "version_unrecognized",
            path=raw,
            sha256=actual,
            detail=output[:200] or f"exit code {result.returncode}",
        )
    version, platform = match.groups()
    if version != expected_version:
        return BinaryCheck(
            False,
            "version_mismatch",
            path=raw,
            sha256=actual,
            version=version,
            platform=platform,
            detail=expected_version,
        )
    if platform not in supported:
        return BinaryCheck(
            False,
            "platform_mismatch",
            path=raw,
            sha256=actual,
            version=version,
            platform=platform,
            detail=", ".join(supported) or "none",
        )
    return BinaryCheck(
        True,
        "verified",
        path=str(path),
        sha256=actual,
        version=version,
        platform=platform,
    )


def expected_shim_platforms() -> tuple[str, ...]:
    return host_admission.expected_shim_platforms()


# ---------------------------------------------------------------------------
# Release identity (0.8.3 U01): the trusted SHA-256 comes from the release
# ---------------------------------------------------------------------------

# The two files the launcher keeps in the runtime directory.
DISCOVERY_CACHE_FILE = "shim-discovery.json"
RELEASE_CACHE_FILE = "shim-release.json"
LAUNCHER_DIRECTORY = "launcher"
MANIFEST_GENERATION_TIMEOUT_SECONDS = 180


@dataclass(frozen=True)
class ReleaseIdentity:
    """What the project's GitHub release says about one launcher version.

    ``state`` is one of:

    - ``verified``: the local file is the released asset, and ``provenance``
      is the ``shim_binary.source`` record of that fact.
    - ``mismatch``: a local file is there and is not the released asset.
    - ``missing``: no local file, and the release has the asset.
    - ``unavailable``: nothing can be proven. ``reason_code`` says why: no
      release for this version, no asset for this platform, no digest, or no
      metadata and no usable copy.

    ``from_cache`` tells that the API could not be reached and the offline
    copy answered.
    """

    state: str
    reason_code: str
    detail: str
    tag: str | None = None
    asset_name: str | None = None
    released_sha256: str | None = None
    asset_size: int | None = None
    file_sha256: str | None = None
    from_cache: bool = False
    provenance: dict[str, str | None] | None = None
    asset: release_source.ReleaseAsset | None = None


def release_identity(
    path_text: str,
    *,
    version: str | None = None,
    runtime_dir: Path | None = None,
    platforms: tuple[str, ...] | None = None,
    open_url: Callable[..., Any] | None = None,
) -> ReleaseIdentity:
    """Compare one local launcher file with the released asset of ``version``.

    The metadata comes from the project's GitHub releases. When they cannot
    be reached, the copy in the runtime directory answers, if there is one.
    Nothing is downloaded here and no setting is written.
    """
    wanted = version or host_admission.EXPECTED_SHIM_VERSION
    tag = release_source.normalize_tag(wanted)
    supported = expected_shim_platforms() if platforms is None else platforms
    cache = Path(runtime_dir) / RELEASE_CACHE_FILE if runtime_dir is not None else None
    try:
        release = release_source.fetch_release(
            release_source.PROJECT_REPOSITORY, tag, open_url=open_url
        )
        if cache is not None:
            try:
                release_source.save_release_cache(cache, release)
            except OSError:
                pass
    except release_source.ReleaseSourceError as error:
        release = release_source.load_release_cache(cache) if cache is not None else None
        if release is None:
            return ReleaseIdentity("unavailable", error.reason_code, str(error), tag=tag)
        from_cache = True
    else:
        from_cache = False
    asset = next(
        (
            found
            for platform in supported
            if (found := release.launcher_asset(wanted, platform)) is not None
        ),
        None,
    )
    if asset is None:
        return ReleaseIdentity(
            "unavailable",
            "asset_not_found",
            f"the release {release.tag} has no launcher for version {wanted} on this computer",
            tag=release.tag,
        )
    common = {
        "tag": release.tag,
        "asset_name": asset.name,
        "released_sha256": (asset.digest or "").removeprefix("sha256:") or None,
        "asset_size": asset.size,
        "from_cache": from_cache,
        "asset": asset,
    }
    raw = path_text.strip()
    if not raw or not Path(raw).is_file():
        where = raw or "(no path)"
        return ReleaseIdentity(
            "missing",
            "file_missing",
            f"no launcher file at {where}; the release {release.tag} provides {asset.name}",
            **common,
        )
    if asset.digest is None:
        return ReleaseIdentity(
            "unavailable",
            "digest_missing",
            f"the release {release.tag} reports no digest for {asset.name}",
            **common,
        )
    check = release_source.check_file(raw, asset)
    if check.matches is True:
        provenance = release_source.release_provenance(
            release, asset, verified_at=release_source.utc_now_text()
        )
        return ReleaseIdentity(
            "verified",
            "verified",
            f"{Path(raw).name} is the released {asset.name} of {release.tag}",
            file_sha256=check.sha256,
            provenance=provenance,
            **common,
        )
    return ReleaseIdentity(
        "mismatch",
        "sha256_mismatch",
        f"{Path(raw).name} is not the released {asset.name}: its SHA-256 is {check.sha256}",
        file_sha256=check.sha256,
        **common,
    )


def identity_provenance(identity: ReleaseIdentity) -> dict[str, str | None] | None:
    """Return the ``shim_binary.source`` record of a released launcher.

    The record names the release and the digest the release reports. The
    caller verifies the file against that digest before it records anything.
    """
    if identity.released_sha256 is None or identity.asset_name is None or identity.tag is None:
        return None
    return {
        "kind": "github_release",
        "repository": release_source.PROJECT_REPOSITORY,
        "tag": identity.tag,
        "asset": identity.asset_name,
        "digest": identity.released_sha256,
        "verified_at": release_source.utc_now_text(),
    }


def download_launcher(identity: ReleaseIdentity, runtime_dir: Path | str, **options: Any) -> Path:
    """Download the released launcher into the runtime directory and return it.

    Only a caller that asked for a download calls this. The file is published
    only when its size and digest equal the release metadata.
    """
    if identity.asset is None or identity.state not in {"missing", "mismatch"}:
        raise release_source.ReleaseSourceError(
            "download_not_offered", "the release offers no launcher to download here"
        )
    directory = Path(runtime_dir) / LAUNCHER_DIRECTORY
    downloaded = release_source.download_asset(
        identity.asset, directory / identity.asset.name, **options
    )
    return Path(downloaded)


# ---------------------------------------------------------------------------
# Discovery manifest (0.8.3 U03): what the launcher will answer discovery with
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ManifestState:
    """The discovery manifest of the ownership domain, as the launcher uses it.

    ``state`` is one of:

    - ``not_needed``: the transport is ``python``.
    - ``ready``: the cache describes this startup.
    - ``stale``: a cache exists and does not describe this startup. The
      launcher generates it again at its next start.
    - ``missing``: no cache yet. The launcher generates it at its next start.
    - ``cannot_generate``: no usable cache and no interpreter to generate
      one. Every request then goes to the Python server.
    - ``failed``: a generation that was asked for did not succeed.
    """

    state: str
    path: Path | None
    problems: tuple[str, ...] = ()


def launch_environment() -> dict[str, str]:
    """The environment a client gives the launcher, as far as this window knows.

    Every client entry names the settings file. The other variables come
    from this window's own environment.
    """
    environ = dict(os.environ)
    location = _settings_location_path()
    if location is not None:
        environ[SETTINGS_PATH_ENV] = location
    return environ


def _settings_location_path() -> str | None:
    """The settings file this window edits, or None when it cannot be resolved."""
    from comsol_mcp.settings import resolve_settings_location

    try:
        return str(resolve_settings_location().path)
    except SettingsError, OSError:
        return None


def configured_interpreter(document: Mapping[str, Any]) -> str | None:
    """The interpreter the settings name, or None."""
    python = document.get("python")
    if isinstance(python, Mapping):
        value = python.get("executable")
        if isinstance(value, str) and value.strip():
            return value
    return None


def manifest_state(
    document: Mapping[str, Any],
    runtime_dir: Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> ManifestState:
    """Report the discovery manifest the launcher will use for this document."""
    if str(get_value_safe(document, "transport") or "python") != "shim":
        return ManifestState("not_needed", None)
    directory = runtime_dir if runtime_dir is not None else configured_runtime_dir(document)
    if directory is None:
        return ManifestState("cannot_generate", None, ("the runtime directory cannot be resolved",))
    path = Path(directory) / DISCOVERY_CACHE_FILE
    has_interpreter = configured_interpreter(document) is not None
    if not path.is_file():
        return ManifestState("missing" if has_interpreter else "cannot_generate", path)
    from comsol_mcp import discovery_manifest

    try:
        discovery_manifest.load_manifest(path, launch_environment() if environ is None else environ)
    except discovery_manifest.ManifestStaleError as error:
        return ManifestState(
            "stale" if has_interpreter else "cannot_generate", path, tuple(error.problems)
        )
    except (OSError, ValueError) as error:
        return ManifestState(
            "stale" if has_interpreter else "cannot_generate",
            path,
            (f"the file is damaged: {error}",),
        )
    return ManifestState("ready", path)


def refresh_manifest(
    document: Mapping[str, Any],
    runtime_dir: Path | None = None,
    *,
    runner: Callable[..., Any] = subprocess.run,
    environ: Mapping[str, str] | None = None,
) -> ManifestState:
    """Generate the discovery manifest now with the configured interpreter.

    This is what the launcher does at its next start when the manifest is
    missing or stale. Doing it here only moves that work ahead of the start.
    """
    interpreter = configured_interpreter(document)
    if interpreter is None:
        return manifest_state(document, runtime_dir, environ=environ)
    directory = runtime_dir if runtime_dir is not None else configured_runtime_dir(document)
    if directory is None:
        return ManifestState("failed", None, ("the runtime directory cannot be resolved",))
    path = Path(directory) / DISCOVERY_CACHE_FILE
    try:
        completed = runner(
            [
                interpreter,
                "-m",
                "comsol_mcp.discovery_manifest",
                "generate",
                "--output",
                str(path),
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=MANIFEST_GENERATION_TIMEOUT_SECONDS,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return ManifestState("failed", path, (str(error),))
    if completed.returncode != 0:
        tail = (getattr(completed, "stderr", "") or "").strip()[-600:]
        return ManifestState(
            "failed", path, (f"the generator exited with {completed.returncode}: {tail}",)
        )
    return manifest_state(document, directory, environ=environ)


def get_value_safe(document: Mapping[str, Any], dotted: str) -> Any:
    value: Any = document
    for part in dotted.split("."):
        if not isinstance(value, Mapping):
            return None
        value = value.get(part)
    return value


@dataclass
class HostObservation:
    """Verified hosts, UNKNOWN observations, and the admission record."""

    hosts: list[str] = field(default_factory=list)
    unknowns: list[str] = field(default_factory=list)
    admission: dict[str, Any] = field(default_factory=dict)

    @property
    def state(self) -> str:
        if self.hosts:
            return "running"
        if self.unknowns:
            return "unknown"
        return "none"

    @property
    def active_transport(self) -> str | None:
        if self.admission.get("state") == "active":
            return self.admission.get("transport_mode")
        return None


def configured_runtime_dir(document: Mapping[str, Any]) -> Path | None:
    """The ownership domain a settings document configures, or None."""
    try:
        report = normalize_settings_document(deepcopy(dict(document)))
    except Exception:  # noqa: BLE001 - any failure means the domain is unknown
        return None
    directory = report["settings"].get("runtime", {}).get("directory")
    return Path(directory) if directory else None


def _is_host_command(cmdline: list[str]) -> bool:
    for index, argument in enumerate(cmdline):
        if argument == "-m" and index + 1 < len(cmdline):
            if cmdline[index + 1] in {"comsol_mcp.server", "comsol_mcp"}:
                return True
        name = Path(argument).name.lower()
        if name in {"comsol-mcp", "comsol-mcp.exe", "comsol-mcp-script.py"}:
            return True
    return False


def observe_hosts(
    runtime_dir: Path | None,
    *,
    process_iter: Callable[..., Any] | None = None,
    own_pid: int | None = None,
) -> HostObservation:
    """Collect verified MCP hosts and UNKNOWN observations.

    Two sources must both be clear: the admission record of the configured
    domain (authoritative for 0.8.2 hosts, including the solver lease that a
    retained-version host holds) and a process inventory (hosts in any
    domain, of either transport). A process whose identity cannot be read
    is UNKNOWN, never "absent".
    """
    observation = HostObservation()
    me = os.getpid() if own_pid is None else own_pid

    if runtime_dir is None:
        observation.unknowns.append("the configured ownership domain cannot be resolved")
    else:
        status = host_admission.status(runtime_dir, assess_cleanup=True)
        observation.admission = status
        state = status.get("state")
        if state == "active":
            observation.hosts.append(
                f"{status.get('transport_mode')} host PID {status.get('pid')} "
                "(verified admission record)"
            )
        elif state == "uncertain":
            observation.unknowns.append(f"admission record: {status.get('reason')}")
        elif state == "stale":
            cleanup = status.get("cleanup") or {}
            if cleanup.get("state") != "verified":
                observation.unknowns.append(
                    f"a previous {status.get('transport_mode')} host (PID {status.get('pid')}) "
                    f"exited without verified cleanup: {cleanup.get('reason')}"
                )
        try:
            host_admission.solver_lease_evidence(runtime_dir)
        except host_admission.HostAdmissionError as exc:
            if exc.reason_code == "admission_domain_busy":
                observation.hosts.append(f"solver owner: {exc}")
            else:
                observation.unknowns.append(f"solver lease: {exc}")

    try:
        import psutil

        iterator = process_iter or psutil.process_iter
        for proc in iterator(["pid", "name", "cmdline"]):
            info = proc.info
            pid = info.get("pid")
            if pid == me:
                continue
            name = str(info.get("name") or "").lower()
            stem = name.removesuffix(".exe")
            if stem.startswith("comsol-mcp-shim"):
                observation.hosts.append(f"{info.get('name')} (PID {pid})")
                continue
            if stem.startswith("comsol-mcp") and stem not in _NON_HOST_SCRIPTS:
                observation.hosts.append(f"{info.get('name')} (PID {pid})")
                continue
            if not stem.startswith("python"):
                continue
            cmdline = info.get("cmdline")
            if not cmdline:
                observation.unknowns.append(
                    f"{info.get('name')} (PID {pid}): its command line cannot be read"
                )
                continue
            if _is_host_command(list(cmdline)):
                observation.hosts.append(f"{info.get('name')} (PID {pid})")
    except Exception as exc:  # noqa: BLE001 - an incomplete inventory is UNKNOWN
        observation.unknowns.append(f"the process inventory is incomplete: {exc}")
    return observation


class SwitchRefused(Exception):
    """A transport switch was refused with a stable reason code."""

    def __init__(self, reason_code: str, detail: str = ""):
        self.reason_code = reason_code
        self.detail = detail
        super().__init__(detail or reason_code)


def plan_switch(
    document: Mapping[str, Any],
    mode: str,
    binary: BinaryCheck | None,
    *,
    interpreter: str | None = None,
    source: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """Return the complete settings document for the requested mode.

    Shim mode records the verified binary identity (path, SHA-256, version,
    platform) and pins ``runtime.directory`` to one literal absolute path so
    the shim resolves the same ownership domain as Python. ``interpreter``
    fills ``python.executable`` when the document names none. ``source`` is
    the release record of the verified SHA-256; when it names another digest,
    or when there is none, the SHA-256 counts as entered by hand. The result
    must pass the real settings validator; nothing is written here.
    """
    if mode not in host_admission.TRANSPORT_MODES:
        raise SwitchRefused("mode_invalid", mode)
    planned = deepcopy(dict(document))
    planned["schema_name"] = SETTINGS_SCHEMA
    planned["schema_version"] = SETTINGS_VERSION
    planned["transport"] = mode
    if interpreter is not None:
        python = planned.get("python")
        if not isinstance(python, dict):
            python = {}
            planned["python"] = python
        python["executable"] = python.get("executable") or interpreter
    if mode == "shim":
        if binary is None or not binary.ok:
            raise SwitchRefused("binary_unverified", binary.reason_code if binary else "")
        if binary.sha256 is None:
            # A verified program always reports the digest it was verified
            # against; a check result without one verified nothing.
            raise SwitchRefused("binary_unverified", "sha256_missing")
        # The confirmation verified that the program has exactly the SHA-256
        # the user entered. That is where the trusted value came from, so the
        # switch records it. A later check against a project release replaces
        # this record.
        planned["shim_binary"] = {
            "path": binary.path,
            "sha256": binary.sha256,
            "version": binary.version,
            "platform": binary.platform,
            "source": verified_source(binary.sha256, source),
        }
        runtime = planned.get("runtime")
        if not isinstance(runtime, dict):
            runtime = {}
            planned["runtime"] = runtime
        if not is_concrete_runtime_path(runtime.get("directory")):
            resolved = configured_runtime_dir(document)
            if resolved is None or not is_concrete_runtime_path(str(resolved)):
                raise SwitchRefused(
                    "runtime_unresolved",
                    "the runtime directory cannot be pinned to one literal path",
                )
            runtime["directory"] = str(resolved)
    try:
        report = normalize_settings_document(deepcopy(planned))
    except SettingsError as exc:
        raise SwitchRefused("settings_invalid", str(exc)) from exc
    if report["errors"]:
        raise SwitchRefused(
            "settings_invalid",
            "; ".join(f"{error['path']}: {error['message']}" for error in report["errors"]),
        )
    return planned


def verified_source(sha256: str, source: Mapping[str, str | None] | None) -> dict[str, str | None]:
    """Return the ``shim_binary.source`` record of one verified SHA-256.

    A release record counts only when it names this digest. Anything else is
    a SHA-256 the user entered.
    """
    verified_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    record: dict[str, str | None] = {
        **empty_shim_source(),
        "digest": sha256,
        "verified_at": verified_at,
    }
    if (
        source is not None
        and source.get("digest") == sha256
        and source.get("kind") == "github_release"
    ):
        # Only the fields of the record; anything else in the source stays out.
        record.update({key: value for key, value in source.items() if key in SHIM_SOURCE_FIELDS})
        record.update({"kind": "github_release", "digest": sha256, "verified_at": verified_at})
        return record
    record["kind"] = "manual"
    return record


def describe_modes(configured: str, observation: HostObservation) -> dict[str, Any]:
    """Configured mode and verified active host, kept separate on purpose."""
    pending = (
        observation.active_transport is not None and observation.active_transport != configured
    )
    return {
        "configured": configured,
        "state": observation.state,
        "hosts": list(observation.hosts),
        "unknowns": list(observation.unknowns),
        "active_transport": observation.active_transport,
        "pending_restart": pending,
    }
