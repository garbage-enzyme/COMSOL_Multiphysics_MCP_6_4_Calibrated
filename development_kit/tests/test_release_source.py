"""Release identity for the launcher (comsol_mcp.release_source), without a network."""

from __future__ import annotations

import email.message
import hashlib
import json
import urllib.error
from pathlib import Path

import pytest

from comsol_mcp import release_source
from comsol_mcp.release_source import (
    PROJECT_REPOSITORY,
    RELEASE_METADATA_SCHEMA,
    ReleaseAsset,
    ReleaseSourceError,
    asset_name,
    check_file,
    download_asset,
    fetch_release,
    load_release_cache,
    manual_provenance,
    normalize_tag,
    release_document,
    release_from_document,
    release_provenance,
    save_release_cache,
)

LINUX_SHA = "35ffee6659712e425445e56fa317ee54ed434f6f9211fda4c56a70b4b4151bfc"
WINDOWS_SHA = "83cda49c777bca68e16d3b6d7f6655bac1caf119de2ea0ecea17f37b483dded3"
WHEEL_SHA = "ceb328ba26ffb1555dcf2c3996f9dfd2df797ba151bd0a3e8940c9a5c966138b"

# The shape of one release as the GitHub API reports it (v0.8.2, shortened).
RELEASE_V082 = {
    "tag_name": "v0.8.2",
    "name": "alpha8.2",
    "draft": False,
    "prerelease": True,
    "published_at": "2026-11-16T11:24:50Z",
    "assets": [
        {
            "name": "comsol-mcp-shim-0.8.2-linux-x86_64-gnu",
            "size": 753176,
            "digest": f"sha256:{LINUX_SHA}",
            "browser_download_url": "https://github.com/o/r/releases/download/v0.8.2/comsol-mcp-shim-0.8.2-linux-x86_64-gnu",
        },
        {
            "name": "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe",
            "size": 690176,
            "digest": f"sha256:{WINDOWS_SHA}",
            "browser_download_url": "https://github.com/o/r/releases/download/v0.8.2/comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe",
        },
        {
            "name": "comsol_mcp-0.8.2-py3-none-any.whl",
            "size": 1179988,
            "digest": f"sha256:{WHEEL_SHA}",
            "browser_download_url": "https://github.com/o/r/releases/download/v0.8.2/comsol_mcp-0.8.2-py3-none-any.whl",
        },
    ],
}
TAG_URL = "https://api.github.com/repos/o/r/releases/tags/v0.8.2"
LIST_URL = "https://api.github.com/repos/o/r/releases?per_page=20"


class Response:
    """What ``urlopen`` returns: a context manager with ``read`` and headers."""

    def __init__(self, payload: bytes, headers: dict[str, str] | None = None) -> None:
        self.payload = payload
        self.headers = headers or {}

    def __enter__(self) -> Response:
        return self

    def __exit__(self, *_exception: object) -> bool:
        return False

    def read(self, limit: int = -1) -> bytes:
        chunk, self.payload = self.payload[:limit], self.payload[limit:]
        return chunk


def opener_for(*responses: object):
    """Answer each call with the next response, and record every request."""
    calls: list[dict[str, str | None]] = []
    remaining = list(responses)

    def open(request, timeout=None):
        calls.append(
            {"url": request.full_url, "timeout": timeout, "accept": request.get_header("Accept")}
        )
        answer = remaining.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    open.calls = calls  # type: ignore[attr-defined]
    return open


def json_response(document: object) -> Response:
    return Response(json.dumps(document).encode("utf-8"))


def http_error(code: int, remaining: str | None = None) -> urllib.error.HTTPError:
    headers = email.message.Message()
    if remaining is not None:
        headers["X-RateLimit-Remaining"] = remaining
    return urllib.error.HTTPError("https://api.github.com/x", code, "refused", headers, None)


def test_asset_names_follow_the_release_convention():
    assert (
        asset_name("0.8.2", "x86_64-pc-windows-gnu")
        == "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe"
    )
    assert (
        asset_name("0.8.2", "x86_64-unknown-linux-gnu") == "comsol-mcp-shim-0.8.2-linux-x86_64-gnu"
    )
    assert normalize_tag("0.8.2") == "v0.8.2"
    assert normalize_tag("v0.8.2") == "v0.8.2"


def test_a_release_is_read_by_tag_with_its_asset_digests():
    opener = opener_for(json_response(RELEASE_V082))
    release = fetch_release("o/r", "v0.8.2", open_url=opener)
    assert (release.tag, release.prerelease, release.published_at) == (
        "v0.8.2",
        True,
        "2026-11-16T11:24:50Z",
    )
    windows = release.launcher_asset("0.8.2", "x86_64-pc-windows-gnu")
    assert windows is not None and windows.digest == f"sha256:{WINDOWS_SHA}"
    assert windows.size == 690176
    assert release.launcher_asset("0.8.2", "x86_64-pc-windows-msvc") is None
    assert release.asset("absent") is None
    call = opener.calls[0]
    assert call["url"] == TAG_URL
    # An anonymous, versioned API read with a named caller.
    assert call["accept"] == "application/vnd.github+json"
    assert call["timeout"] == release_source.TIMEOUT_SECONDS


def test_the_newest_published_release_is_taken_from_the_list():
    opener = opener_for(
        json_response(
            [
                {**RELEASE_V082, "tag_name": "v0.8.3", "draft": True},
                RELEASE_V082,
                {**RELEASE_V082, "tag_name": "v0.8.1"},
            ]
        )
    )
    release = fetch_release("o/r", open_url=opener)
    assert release.tag == "v0.8.2", "the draft is not published and is skipped"
    assert opener.calls[0]["url"] == LIST_URL


@pytest.mark.parametrize(
    ("answer", "reason_code"),
    [
        (http_error(404), "release_not_found"),
        (http_error(403, "0"), "rate_limited"),
        (http_error(429, "0"), "rate_limited"),
        (http_error(403), "http_error"),
        (http_error(500), "http_error"),
        (urllib.error.URLError("name resolution failed"), "network_error"),
        (TimeoutError(), "network_error"),
        (json_response([RELEASE_V082]), "invalid_metadata"),
        (Response(b"not json"), "invalid_metadata"),
        (Response(b"\xff\xfe"), "invalid_metadata"),
        (json_response({**RELEASE_V082, "assets": "none"}), "invalid_metadata"),
        (json_response({**RELEASE_V082, "tag_name": "nightly"}), "invalid_metadata"),
        (
            json_response(
                {
                    **RELEASE_V082,
                    "assets": [
                        {
                            "name": "a",
                            "size": 1,
                            "digest": "sha256:zz",
                            "browser_download_url": "https://x/a",
                        }
                    ],
                }
            ),
            "invalid_metadata",
        ),
        (
            json_response(
                {
                    **RELEASE_V082,
                    "assets": [
                        {
                            "name": "a",
                            "size": 1,
                            "digest": "sha512:00",
                            "browser_download_url": "https://x/a",
                        }
                    ],
                }
            ),
            "digest_unsupported",
        ),
        (
            json_response(
                {
                    **RELEASE_V082,
                    "assets": [
                        {
                            "name": "a",
                            "size": 1,
                            "digest": f"sha256:{WHEEL_SHA}",
                            "browser_download_url": "http://x/a",
                        }
                    ],
                }
            ),
            "invalid_metadata",
        ),
    ],
)
def test_every_failed_read_names_a_reason(answer, reason_code):
    with pytest.raises(ReleaseSourceError) as error:
        fetch_release("o/r", "v0.8.2", open_url=opener_for(answer))
    assert error.value.reason_code == reason_code
    assert str(error.value).startswith(f"[{reason_code}]")


def test_an_empty_release_list_is_not_found():
    with pytest.raises(ReleaseSourceError) as error:
        fetch_release("o/r", open_url=opener_for(json_response([{**RELEASE_V082, "draft": True}])))
    assert error.value.reason_code == "release_not_found"


@pytest.mark.parametrize(
    "repository", ["owner", "https://github.com/o/r", "o/r/extra", "", "o/r?x=1", "../r"]
)
def test_a_repository_is_one_owner_and_one_name(repository):
    with pytest.raises(ReleaseSourceError) as error:
        fetch_release(repository, "v0.8.2", open_url=opener_for())
    assert error.value.reason_code == "repository_invalid"


def test_a_tag_is_a_version():
    with pytest.raises(ReleaseSourceError) as error:
        fetch_release("o/r", "../../user", open_url=opener_for())
    assert error.value.reason_code == "tag_invalid"


def test_the_project_repository_is_well_formed():
    # The constant passes validation and reaches the API (here: a 404 answer).
    with pytest.raises(ReleaseSourceError) as error:
        fetch_release(PROJECT_REPOSITORY, "v0.8.2", open_url=opener_for(http_error(404)))
    assert error.value.reason_code == "release_not_found"


def release_fixture() -> release_source.Release:
    return fetch_release("o/r", "v0.8.2", open_url=opener_for(json_response(RELEASE_V082)))


def test_the_cache_round_trips_and_expires(tmp_path: Path):
    release = release_fixture()
    path = tmp_path / "nested" / "release.json"
    save_release_cache(path, release, fetched_at=1_800_000_000)
    cached = load_release_cache(path, now=1_800_000_100)
    assert cached == release
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["schema_name"] == RELEASE_METADATA_SCHEMA
    assert document["fetched_at"] == "2027-01-15T08:00:00Z"
    # Past the age limit the copy is not used; without a limit it always is.
    one_week = 7 * 24 * 60 * 60
    assert load_release_cache(path, now=1_800_000_000 + one_week + 1) is None
    assert (
        load_release_cache(path, now=1_800_000_000 + one_week + 1, max_age_seconds=None) == release
    )
    # A timestamp from the future is not a usable copy either.
    assert load_release_cache(path, now=1_799_999_999) is None


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{",
        "[]",
        '{"schema_name": "other"}',
        (
            '{"schema_name": "comsol_mcp.release_metadata", "schema_version": "9.0.0", '
            '"fetched_at": "2027-01-15T08:00:00Z", "release": {}}'
        ),
        pytest.param("x" * (release_source.MAX_METADATA_BYTES + 1), id="oversized"),
    ],
)
def test_a_damaged_cache_is_no_cache(tmp_path: Path, content: str):
    path = tmp_path / "release.json"
    path.write_text(content, encoding="utf-8")
    assert load_release_cache(path) is None
    assert load_release_cache(tmp_path / "absent.json") is None


def test_a_cache_document_with_a_malformed_release_is_refused():
    document = release_document(release_fixture())
    document["release"]["assets"][0]["digest"] = "md5:00"
    with pytest.raises(ReleaseSourceError) as error:
        release_from_document(document)
    assert error.value.reason_code == "digest_unsupported"


def test_a_local_file_is_compared_with_the_release(tmp_path: Path):
    release = release_fixture()
    asset = release.asset("comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe")
    assert check_file(tmp_path / "missing.exe", asset) == release_source.FileCheck(
        False, None, None, False
    )
    # Same size, other bytes: the digest decides.
    payload = b"MZ" + bytes(690174)
    digest = hashlib.sha256(payload).hexdigest()
    assert digest != WINDOWS_SHA
    other = tmp_path / "other.exe"
    other.write_bytes(payload)
    assert check_file(other, asset) == release_source.FileCheck(True, 690176, digest, False)
    # Size and digest both agree with the release.
    exact = ReleaseAsset(asset.name, len(payload), f"sha256:{digest}", asset.url)
    assert check_file(other, exact).matches is True
    # Without a released digest nothing is proven either way.
    no_digest = ReleaseAsset(asset.name, len(payload), None, asset.url)
    assert check_file(other, no_digest) == release_source.FileCheck(True, 690176, None, None)
    # Another size is a mismatch; the digest of the file is still reported.
    short = tmp_path / "short.exe"
    short.write_bytes(b"MZ")
    assert check_file(short, asset) == release_source.FileCheck(
        True, 2, hashlib.sha256(b"MZ").hexdigest(), False
    )


def test_a_download_is_published_only_when_it_matches_the_release(tmp_path: Path):
    asset = ReleaseAsset(
        "tool.exe", 5, "sha256:" + hashlib.sha256(b"12345").hexdigest(), "https://x/tool.exe"
    )
    target = tmp_path / "tools" / "tool.exe"
    opener = opener_for(Response(b"12345"))
    assert download_asset(asset, target, open_url=opener) == target
    assert target.read_bytes() == b"12345"
    assert [path.name for path in target.parent.iterdir()] == ["tool.exe"], "no partial file stays"

    # A tampered download never replaces a working file.
    tampered = ReleaseAsset("tool.exe", 5, "sha256:" + "0" * 64, "https://x/tool.exe")
    with pytest.raises(ReleaseSourceError) as error:
        download_asset(tampered, target, open_url=opener_for(Response(b"12345")))
    assert error.value.reason_code == "digest_mismatch"
    assert target.read_bytes() == b"12345"
    assert [path.name for path in target.parent.iterdir()] == ["tool.exe"]

    # A short or long transfer is refused as well.
    for payload, code in ((b"1234", "digest_mismatch"), (b"123456", "digest_mismatch")):
        with pytest.raises(ReleaseSourceError) as short_error:
            download_asset(asset, target, open_url=opener_for(Response(payload)))
        assert short_error.value.reason_code == code
    assert target.read_bytes() == b"12345"
    assert [path.name for path in target.parent.iterdir()] == ["tool.exe"]


def test_a_failed_download_leaves_nothing_behind(tmp_path: Path):
    asset = ReleaseAsset("tool.exe", 5, "sha256:" + "a" * 64, "https://x/tool.exe")
    target = tmp_path / "tool.exe"
    for answer, code in (
        (http_error(404), "http_error"),
        (urllib.error.URLError("offline"), "network_error"),
    ):
        with pytest.raises(ReleaseSourceError) as error:
            download_asset(asset, target, open_url=opener_for(answer))
        assert error.value.reason_code == code
    assert list(tmp_path.iterdir()) == []


def test_an_asset_over_the_byte_bound_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(release_source, "MAX_ASSET_BYTES", 8)
    payload = b"123456789"
    asset = ReleaseAsset(
        "big.exe",
        len(payload),
        "sha256:" + hashlib.sha256(payload).hexdigest(),
        "https://x/big.exe",
    )
    with pytest.raises(ReleaseSourceError) as error:
        download_asset(asset, tmp_path / "big.exe", open_url=opener_for(Response(payload)))
    assert error.value.reason_code == "asset_too_large"
    assert list(tmp_path.iterdir()) == []


def test_an_asset_without_a_digest_cannot_be_downloaded(tmp_path: Path):
    asset = ReleaseAsset("tool.exe", 5, None, "https://x/tool.exe")
    with pytest.raises(ReleaseSourceError) as error:
        download_asset(asset, tmp_path / "tool.exe", open_url=opener_for())
    assert error.value.reason_code == "digest_missing"
    assert list(tmp_path.iterdir()) == []


def test_the_provenance_records_where_the_sha256_came_from():
    release = release_fixture()
    asset = release.launcher_asset("0.8.2", "x86_64-pc-windows-gnu")
    assert release_provenance(release, asset, verified_at="2026-11-30T00:00:00Z") == {
        "kind": "github_release",
        "repository": "o/r",
        "tag": "v0.8.2",
        "asset": "comsol-mcp-shim-0.8.2-windows-x86_64-gnu.exe",
        "digest": WINDOWS_SHA,
        "verified_at": "2026-11-30T00:00:00Z",
    }
    with pytest.raises(ReleaseSourceError) as error:
        release_provenance(release, ReleaseAsset("a", 1, None, "https://x/a"), verified_at="t")
    assert error.value.reason_code == "digest_missing"
    assert manual_provenance(WINDOWS_SHA.upper(), verified_at="2026-11-30T00:00:00Z") == {
        "kind": "manual",
        "repository": None,
        "tag": None,
        "asset": None,
        "digest": WINDOWS_SHA,
        "verified_at": "2026-11-30T00:00:00Z",
    }
    with pytest.raises(ReleaseSourceError):
        manual_provenance("zz", verified_at="t")


def test_the_provenance_is_a_settings_source(tmp_path):
    from comsol_mcp.settings import normalize_settings_document

    release = release_fixture()
    asset = release.launcher_asset("0.8.2", "x86_64-pc-windows-gnu")
    document = {
        "schema_name": "comsol_mcp.settings",
        "schema_version": "1.5.0",
        "profile": {"name": "core"},
        "transport": "python",
        "shim_binary": {
            # The validator reads the path as this platform does.
            "path": str(tmp_path / "shim" / "comsol-mcp-shim.exe"),
            "sha256": WINDOWS_SHA,
            "version": "0.8.2",
            "platform": "x86_64-pc-windows-gnu",
            "source": release_provenance(release, asset, verified_at="2026-11-30T00:00:00Z"),
        },
    }
    assert normalize_settings_document(document)["errors"] == []
    document["shim_binary"]["source"] = manual_provenance(
        WINDOWS_SHA, verified_at="2026-11-30T00:00:00Z"
    )
    assert normalize_settings_document(document)["errors"] == []
