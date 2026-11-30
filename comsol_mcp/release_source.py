"""Release identity for the standalone launcher (0.8.3 U01).

The trusted SHA-256 of a shim binary comes from the project's GitHub
releases. The GitHub release API reports one digest per asset. This module
reads that metadata, keeps a copy for offline use, checks a local file against
it, and downloads an asset only when a caller asks for it.

Nothing here writes settings and nothing here changes a working selection. A
caller that cannot obtain metadata keeps the selection it has and reports the
reason code. All releases of this project are pre-releases, so the module
reads a release by tag or takes the newest published one from the list. The
``latest`` endpoint of the API omits pre-releases and answers 404 here.

Network access stays inside the two functions that name it. Each takes the
opener it uses, so tests run without a network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RELEASE_METADATA_SCHEMA = "comsol_mcp.release_metadata"
RELEASE_METADATA_VERSION = "1.0.0"

API_ROOT = "https://api.github.com"
API_VERSION_HEADER = "2022-11-28"
TIMEOUT_SECONDS = 20.0
MAX_METADATA_BYTES = 2 * 1024 * 1024
MAX_ASSET_BYTES = 64 * 1024 * 1024
DOWNLOAD_BLOCK_BYTES = 256 * 1024
# The cache answers for this long when the API cannot be reached.
DEFAULT_CACHE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60
# The project repository that publishes the launcher.
PROJECT_REPOSITORY = "garbage-enzyme/COMSOL_Multiphysics_MCP_6_4_Calibrated"

_REPOSITORY = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,38}[A-Za-z0-9])?/[A-Za-z0-9_.-]{1,100}")
_TAG = re.compile(r"v?[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?")
_HEX64 = re.compile(r"[0-9a-f]{64}")

Opener = Callable[..., Any]
"""``urllib.request.urlopen`` or a stand-in with the same ``read`` interface."""


class ReleaseSourceError(RuntimeError):
    """A release could not be read or an asset did not match its metadata."""

    def __init__(self, reason_code: str, message: str) -> None:
        super().__init__(f"[{reason_code}] {message}")
        self.reason_code = reason_code


@dataclass(frozen=True)
class ReleaseAsset:
    """One file of a release as the API describes it."""

    name: str
    size: int
    digest: str | None
    url: str


@dataclass(frozen=True)
class Release:
    """One published release and its assets."""

    repository: str
    tag: str
    name: str
    prerelease: bool
    published_at: str
    assets: tuple[ReleaseAsset, ...]

    def asset(self, name: str) -> ReleaseAsset | None:
        return next((asset for asset in self.assets if asset.name == name), None)

    def launcher_asset(self, version: str, platform: str) -> ReleaseAsset | None:
        return self.asset(asset_name(version, platform))


@dataclass(frozen=True)
class FileCheck:
    """What a local file is, compared with one release asset."""

    exists: bool
    size: int | None
    sha256: str | None
    # True when the file has the size and the digest the release reports.
    # False when it differs. None when the release reports no digest, so
    # nothing can be proven either way.
    matches: bool | None


def asset_name(version: str, platform: str) -> str:
    """Return the release asset name of one launcher build.

    ``platform`` is the target triple the launcher reports, for example
    ``x86_64-pc-windows-gnu``. The asset name drops the vendor field and
    names the operating system first: ``windows-x86_64-gnu``.
    """
    parts = platform.split("-")
    if len(parts) < 3:
        raise ReleaseSourceError("platform_invalid", f"{platform!r} is not a target triple")
    # arch, vendor, operating system, then the ABI fields.
    arch, operating_system, abi = parts[0], parts[2], parts[3:]
    suffix = ".exe" if operating_system == "windows" else ""
    return f"comsol-mcp-shim-{version}-{operating_system}-{arch}-{'-'.join(abi)}{suffix}"


def normalize_tag(version: str) -> str:
    """Return the release tag of one package version: ``0.8.2`` -> ``v0.8.2``."""
    return version if version.startswith("v") else f"v{version}"


def _api_request(url: str) -> urllib.request.Request:
    from comsol_mcp import __version__

    # The URL is the fixed API root with a validated repository and tag.
    request = urllib.request.Request(  # noqa: S310 - see the line above
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"comsol-mcp/{__version__}",
            "X-GitHub-Api-Version": API_VERSION_HEADER,
        },
    )
    return request


def _open_payload(url: str, open_url: Opener | None, timeout: float) -> Any:
    """Return the decoded JSON of one API URL: an object or an array."""
    opener = open_url or urllib.request.urlopen
    try:
        with opener(_api_request(url), timeout=timeout) as response:
            payload = response.read(MAX_METADATA_BYTES + 1)
    except urllib.error.HTTPError as error:
        remaining = error.headers.get("X-RateLimit-Remaining") if error.headers else None
        if error.code == 404:
            raise ReleaseSourceError(
                "release_not_found", f"no published release at {url}"
            ) from error
        if error.code in {403, 429} and remaining == "0":
            raise ReleaseSourceError(
                "rate_limited",
                "GitHub limits anonymous API reads for this hour; retry later",
            ) from error
        raise ReleaseSourceError("http_error", f"GitHub answered {error.code} for {url}") from error
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        raise ReleaseSourceError("network_error", f"cannot reach {url}: {error}") from error
    if len(payload) > MAX_METADATA_BYTES:
        raise ReleaseSourceError("invalid_metadata", "the release metadata exceeds the byte bound")
    try:
        return json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReleaseSourceError(
            "invalid_metadata", f"the release metadata is not JSON: {error}"
        ) from error


def _open_json(url: str, open_url: Opener | None, timeout: float) -> dict[str, Any]:
    payload = _open_payload(url, open_url, timeout)
    if not isinstance(payload, dict):
        raise ReleaseSourceError("invalid_metadata", "the release metadata is not a JSON object")
    return payload


def _asset_from_api(entry: Any) -> ReleaseAsset:
    if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
        raise ReleaseSourceError("invalid_metadata", "a release asset has no name")
    size = entry.get("size")
    url = entry.get("browser_download_url")
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise ReleaseSourceError("invalid_metadata", f"asset {entry['name']} has no size")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ReleaseSourceError("invalid_metadata", f"asset {entry['name']} has no download URL")
    digest = entry.get("digest")
    if digest is not None:
        if not isinstance(digest, str) or not digest.startswith("sha256:"):
            raise ReleaseSourceError(
                "digest_unsupported",
                f"asset {entry['name']} reports a digest this program cannot check",
            )
        value = digest.removeprefix("sha256:")
        if _HEX64.fullmatch(value) is None:
            raise ReleaseSourceError(
                "invalid_metadata", f"asset {entry['name']} has a malformed digest"
            )
    return ReleaseAsset(name=entry["name"], size=size, digest=digest, url=url)


def _release_from_api(repository: str, document: Mapping[str, Any]) -> Release:
    tag = document.get("tag_name")
    if not isinstance(tag, str) or _TAG.fullmatch(tag) is None:
        raise ReleaseSourceError("invalid_metadata", "the release has no version tag")
    assets_field = document.get("assets")
    if not isinstance(assets_field, list):
        raise ReleaseSourceError("invalid_metadata", "the release lists no assets")
    assets = tuple(_asset_from_api(entry) for entry in assets_field)
    names = [asset.name for asset in assets]
    if len(names) != len(set(names)):
        raise ReleaseSourceError("invalid_metadata", "the release lists one asset name twice")
    return Release(
        repository=repository,
        tag=tag,
        name=str(document.get("name") or tag),
        prerelease=bool(document.get("prerelease")),
        published_at=str(document.get("published_at") or ""),
        assets=assets,
    )


def _check_repository(repository: str) -> str:
    candidate = repository.strip()
    if _REPOSITORY.fullmatch(candidate) is None:
        raise ReleaseSourceError(
            "repository_invalid", f"{repository!r} is not an owner/name repository"
        )
    return candidate


def fetch_release(
    repository: str,
    tag: str | None = None,
    *,
    open_url: Opener | None = None,
    timeout: float = TIMEOUT_SECONDS,
) -> Release:
    """Read one release from the GitHub API.

    ``tag`` selects one release by its tag. ``None`` selects the newest
    published release that is not a draft. The request is anonymous.
    """
    owner = _check_repository(repository)
    base = f"{API_ROOT}/repos/{owner}/releases"
    if tag is not None:
        if _TAG.fullmatch(tag) is None:
            raise ReleaseSourceError("tag_invalid", f"{tag!r} is not a release tag")
        return _release_from_api(owner, _open_json(f"{base}/tags/{tag}", open_url, timeout))
    listing = _open_payload(f"{base}?per_page=20", open_url, timeout)
    if isinstance(listing, list):
        # The API lists the newest release first. Drafts are not published.
        for entry in listing:
            if isinstance(entry, dict) and not entry.get("draft"):
                return _release_from_api(owner, entry)
    raise ReleaseSourceError(
        "release_not_found", f"{owner} has no published release that is not a draft"
    )


def release_document(release: Release, *, fetched_at: float | None = None) -> dict[str, Any]:
    """Return the cache document of one release."""
    return {
        "schema_name": RELEASE_METADATA_SCHEMA,
        "schema_version": RELEASE_METADATA_VERSION,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(fetched_at or time.time())),
        "release": {
            # The API field names, so one reader serves both inputs.
            "repository": release.repository,
            "tag_name": release.tag,
            "name": release.name,
            "prerelease": release.prerelease,
            "published_at": release.published_at,
            "assets": [
                {
                    "name": asset.name,
                    "size": asset.size,
                    "digest": asset.digest,
                    "browser_download_url": asset.url,
                }
                for asset in release.assets
            ],
        },
    }


def release_from_document(document: Any) -> Release:
    """Return the release one cache document records, or raise ``invalid_metadata``."""
    if (
        not isinstance(document, dict)
        or document.get("schema_name") != RELEASE_METADATA_SCHEMA
        or document.get("schema_version") != RELEASE_METADATA_VERSION
        or not isinstance(document.get("fetched_at"), str)
    ):
        raise ReleaseSourceError("invalid_metadata", "not a release metadata document")
    recorded = document.get("release")
    if not isinstance(recorded, dict):
        raise ReleaseSourceError("invalid_metadata", "the release metadata records no release")
    repository = recorded.get("repository")
    if not isinstance(repository, str):
        raise ReleaseSourceError("invalid_metadata", "the cached release names no repository")
    return _release_from_api(_check_repository(repository), recorded)


def _fetched_epoch(fetched_at: str) -> float:
    """Return the UTC epoch of one cache timestamp."""
    import calendar

    return float(calendar.timegm(time.strptime(fetched_at, "%Y-%m-%dT%H:%M:%SZ")))


def save_release_cache(
    path: str | Path, release: Release, *, fetched_at: float | None = None
) -> None:
    """Keep one release for offline use."""
    from comsol_mcp.durable.io import atomic_write_bytes

    payload = json.dumps(
        release_document(release, fetched_at=fetched_at), indent=2, ensure_ascii=False
    )
    atomic_write_bytes(Path(path), (payload + "\n").encode("utf-8"))


def load_release_cache(
    path: str | Path,
    *,
    max_age_seconds: float | None = DEFAULT_CACHE_MAX_AGE_SECONDS,
    now: float | None = None,
) -> Release | None:
    """Return the cached release, or ``None`` when there is no usable copy."""
    from comsol_mcp.durable.io import read_file_bytes_bounded

    try:
        raw = read_file_bytes_bounded(Path(path), max_bytes=MAX_METADATA_BYTES)
        document = json.loads(raw.decode("utf-8"))
        if not isinstance(document, dict):
            return None
        if max_age_seconds is not None:
            age = (now if now is not None else time.time()) - _fetched_epoch(document["fetched_at"])
            if not 0 <= age <= max_age_seconds:
                return None
        return release_from_document(document)
    except OSError, ValueError, KeyError, TypeError, RuntimeError, ReleaseSourceError:
        return None


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 of one file's bytes."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(DOWNLOAD_BLOCK_BYTES), b""):
            digest.update(block)
    return digest.hexdigest()


def check_file(path: str | Path, asset: ReleaseAsset) -> FileCheck:
    """Compare one local file with the release asset it should be.

    The digest of the file is reported in every case, so a caller can show
    what the file is when it differs.
    """
    target = Path(path)
    if not target.is_file():
        return FileCheck(False, None, None, False)
    size = target.stat().st_size
    if asset.digest is None:
        return FileCheck(True, size, None, None)
    actual = sha256_file(target)
    matches = size == asset.size and actual == asset.digest.removeprefix("sha256:")
    return FileCheck(True, size, actual, matches)


def download_asset(
    asset: ReleaseAsset,
    destination: str | Path,
    *,
    open_url: Opener | None = None,
    timeout: float = TIMEOUT_SECONDS,
) -> Path:
    """Download one release asset and publish it only when it matches.

    The bytes go to a temporary file beside the destination. A file whose
    size or digest differs from the release metadata is deleted and never
    published. The destination is replaced atomically.
    """
    if asset.digest is None:
        raise ReleaseSourceError(
            "digest_missing",
            f"the release reports no digest for {asset.name}; nothing can prove the download",
        )
    if not asset.url.startswith("https://"):
        raise ReleaseSourceError("url_invalid", f"{asset.url} is not an HTTPS release asset URL")
    from comsol_mcp.durable.io import atomic_write_bytes

    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.{_time_token()}.part")
    opener = open_url or urllib.request.urlopen
    digest = hashlib.sha256()
    written = 0
    try:
        # The scheme was checked above; the release names the host.
        request = urllib.request.Request(  # noqa: S310 - HTTPS only, see above
            asset.url, headers={"User-Agent": "comsol-mcp"}
        )
        with opener(request, timeout=timeout) as response, temporary.open("xb") as output:
            while True:
                block = response.read(DOWNLOAD_BLOCK_BYTES)
                if not block:
                    break
                written += len(block)
                if written > MAX_ASSET_BYTES:
                    raise ReleaseSourceError(
                        "asset_too_large", f"{asset.name} exceeds the byte bound"
                    )
                digest.update(block)
                output.write(block)
    except urllib.error.HTTPError as error:
        _discard(temporary)
        raise ReleaseSourceError(
            "http_error", f"GitHub answered {error.code} for {asset.url}"
        ) from error
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        _discard(temporary)
        raise ReleaseSourceError(
            "network_error", f"cannot download {asset.url}: {error}"
        ) from error
    except ReleaseSourceError:
        _discard(temporary)
        raise
    actual = digest.hexdigest()
    if written != asset.size or actual != asset.digest.removeprefix("sha256:"):
        _discard(temporary)
        raise ReleaseSourceError(
            "digest_mismatch",
            f"the downloaded {asset.name} has {written} bytes and SHA-256 {actual}; the "
            f"release reports {asset.size} bytes and {asset.digest}",
        )
    atomic_write_bytes(target, temporary.read_bytes())
    _discard(temporary)
    return target


def _time_token() -> str:
    return f"{int(time.time() * 1000):x}-{os.getpid()}"


def _discard(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def release_provenance(
    release: Release, asset: ReleaseAsset, *, verified_at: str
) -> dict[str, str | None]:
    """Return the ``shim_binary.source`` record of a verified release asset."""
    if asset.digest is None:
        raise ReleaseSourceError(
            "digest_missing", f"the release reports no digest for {asset.name}"
        )
    return {
        "kind": "github_release",
        "repository": release.repository,
        "tag": release.tag,
        "asset": asset.name,
        "digest": asset.digest.removeprefix("sha256:"),
        "verified_at": verified_at,
    }


def manual_provenance(digest: str, *, verified_at: str) -> dict[str, str | None]:
    """Return the ``shim_binary.source`` record of a SHA-256 the user entered."""
    if _HEX64.fullmatch(digest.casefold()) is None:
        raise ReleaseSourceError("digest_invalid", "the SHA-256 must be 64 hexadecimal characters")
    return {
        "kind": "manual",
        "repository": None,
        "tag": None,
        "asset": None,
        "digest": digest.casefold(),
        "verified_at": verified_at,
    }


def utc_now_text() -> str:
    """Return the current UTC time in the form settings record."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


__all__ = [
    "API_ROOT",
    "DEFAULT_CACHE_MAX_AGE_SECONDS",
    "PROJECT_REPOSITORY",
    "RELEASE_METADATA_SCHEMA",
    "RELEASE_METADATA_VERSION",
    "FileCheck",
    "Opener",
    "Release",
    "ReleaseAsset",
    "ReleaseSourceError",
    "asset_name",
    "check_file",
    "download_asset",
    "fetch_release",
    "load_release_cache",
    "manual_provenance",
    "normalize_tag",
    "release_document",
    "release_from_document",
    "release_provenance",
    "save_release_cache",
    "sha256_file",
    "utc_now_text",
]
