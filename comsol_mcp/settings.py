"""One validated project settings file for every MCP startup configuration."""

from __future__ import annotations

import hashlib
import json
import os
import re
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from comsol_mcp.durable import canonical_sha256_v1, read_file_bytes_bounded

SETTINGS_PATH_ENV = "COMSOL_MCP_SETTINGS_PATH"
SETTINGS_SCHEMA = "comsol_mcp.settings"
SETTINGS_VERSION = "1.5.0"
SETTINGS_READABLE_VERSIONS = (
    "1.0.0",
    "1.1.0",
    "1.2.0",
    "1.3.0",
    "1.4.0",
    SETTINGS_VERSION,
)
MAX_SETTINGS_BYTES = 64 * 1024
LOCALAPPDATA_ENV = "LOCALAPPDATA"
PROGRAMDATA_ENV = "PROGRAMDATA"

PROFILE_ENV = "COMSOL_MCP_PROFILE"
RUNTIME_ENV = "COMSOL_MCP_RUNTIME_DIR"
JOBS_ENV = "COMSOL_MCP_JOBS_DIR"
MODEL_READ_ROOTS_ENV = "COMSOL_MCP_MODEL_READ_ROOTS"
ARTIFACT_WRITE_ROOT_ENV = "COMSOL_MCP_ARTIFACT_WRITE_ROOT"
SHARED_SERVER_ENV = "COMSOL_MCP_ENABLE_SHARED_SERVER"
MODEL_MANAGER_ENABLED_ENV = "COMSOL_MCP_ENABLE_MODEL_MANAGER"
MODEL_MANAGER_UPLOAD_ENV = "COMSOL_MCP_ENABLE_MODEL_MANAGER_UPLOAD"
DISCOVERY_PAGINATION_ENV = "COMSOL_MCP_ENABLE_DISCOVERY_PAGINATION"
LEXICAL_DOCS_ENABLED_ENV = "COMSOL_MCP_ENABLE_LEXICAL_DOCS"
MANUALS_ROOT_ENV = "COMSOL_MANUALS_ROOT"
LEXICAL_DOCS_INDEX_ENV = "COMSOL_LEXICAL_DOCS_INDEX_PATH"
SEMANTIC_ENABLED_ENV = "COMSOL_MCP_ENABLE_SEMANTIC_DOCS"
OWNER_ENV = "COMSOL_MCP_OWNER"
SEMANTIC_ROOT_ENV = "COMSOL_SEMANTIC_ROOT"
SEMANTIC_LEXICAL_ENV = "COMSOL_SEMANTIC_LEXICAL_INDEX"
SEMANTIC_MODEL_ENV = "COMSOL_SEMANTIC_MODEL_PATH"
JAVA_HOME_ENV = "JAVA_HOME"
JDK_HOME_ENV = "JDK_HOME"
GUI_LANGUAGES = ("en", "zh-cn", "zh-tw")
GUI_SCALES = ("system", "100", "125", "150", "200")

_PROFILE_NAMES = frozenset(
    {
        "core",
        "basic_fem",
        "wave_optics",
        "electro_chemistry",
        "experimental",
        "full",
        "comsolless_read_only",
    }
)
_EVIDENCE_CHECKS = (
    "outcome_contract_validation",
    "artifact_chain_verification",
    "summary_claim_verification",
    "producer_driver_compatibility",
)
_COMMENT_PREFIX = "_comment"
_LOCALAPPDATA_REFERENCE = "%LOCALAPPDATA%"
_PROGRAMDATA_REFERENCE = "%PROGRAMDATA%"
_DEFAULT_USER_DIR = "comsol_mcp"
_DEFAULT_LOCAL_ROOT = f"{_LOCALAPPDATA_REFERENCE}/{_DEFAULT_USER_DIR}"
_DEFAULT_PROGRAM_ROOT = f"{_PROGRAMDATA_REFERENCE}/{_DEFAULT_USER_DIR}"

_DEFAULT_SETTINGS: dict[str, Any] = {
    "schema_name": SETTINGS_SCHEMA,
    "schema_version": SETTINGS_VERSION,
    "profile": {"name": "core"},
    "runtime": {
        "directory": f"{_DEFAULT_PROGRAM_ROOT}/runtime",
        "jobs_directory": None,
    },
    "paths": {
        "model_read_roots": [f"{_DEFAULT_LOCAL_ROOT}/models"],
        "artifact_write_root": f"{_DEFAULT_PROGRAM_ROOT}/artifacts",
    },
    "shared_server": {"enabled": False},
    # Experimental discovery transport. It changes only how schemas are
    # delivered, never which tools or side effects the profile permits.
    "discovery": {"pagination_enabled": False},
    # One feature switch plus one write switch. The feature enables the Model
    # Manager surface; upload_enabled separately permits saving back to it, so a
    # caller can open, run, and download while writes stay refused.
    "model_manager": {"enabled": False, "upload_enabled": False},
    "evidence_integrity": {
        "checks": {name: True for name in _EVIDENCE_CHECKS},
    },
    "manuals": {"root": None},
    "lexical_docs": {"enabled": False, "index_path": None},
    "semantic_docs": {
        "enabled": False,
        "root": None,
        "model_path": None,
    },
    "ownership": {"owner": None},
    "java": {"java_home": None, "jdk_home": None},
    "comsol": {"installation_root": None},
    # One transport value, never two enabled booleans. "python" keeps the
    # direct Python entry point; "shim" opts into the Rust launcher and
    # requires a validated binary identity in the shim_binary section.
    "transport": "python",
    "shim_binary": {
        "path": None,
        "sha256": None,
        "version": None,
        "platform": None,
        # Where the trusted SHA-256 came from (1.5.0): a project release or
        # a user-attested manual import. Every field is empty when the
        # identity predates provenance recording. The shape never changes.
        "source": {
            "kind": None,
            "repository": None,
            "tag": None,
            "asset": None,
            "digest": None,
            "verified_at": None,
        },
    },
    # The Python implementation of the server. The standalone launcher
    # starts it for "python" transport and as the worker for "shim" transport.
    "python": {"executable": None},
    "gui": {"language": "zh-cn", "scale": "system"},
}


@dataclass(frozen=True)
class SettingsLocation:
    """One resolved read source and its persistent writable target."""

    path: Path
    writable_path: Path
    source: str
    setup_required: bool


class SettingsError(ValueError):
    """Raised when a settings file path or JSON document cannot be trusted."""

    def __init__(self, message: str, *, reason_code: str = "settings_invalid") -> None:
        self.reason_code = reason_code
        super().__init__(message)


class _DuplicateJsonKey(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonKey(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _is_comment_key(key: str) -> bool:
    return key.startswith(_COMMENT_PREFIX)


def _record_error(errors: list[dict[str, str]], location: str, error: Exception) -> None:
    errors.append(
        {
            "path": location,
            "reason_code": getattr(error, "reason_code", "settings_invalid"),
            "error_type": type(error).__name__,
            "message": str(error)[:512],
        }
    )


def _validate_comment(value: Any, *, location: str) -> None:
    if not isinstance(value, str) or len(value) > 2048:
        raise SettingsError(f"{location} must be a bounded English comment string")
    try:
        value.encode("ascii")
    except UnicodeEncodeError as exc:
        raise SettingsError(f"{location} must contain English/ASCII text") from exc
    if any(ord(character) < 32 and character not in "\t\r\n" for character in value):
        raise SettingsError(f"{location} contains an illegal control character")


def _validate_comments(value: Any, *, location: str = "settings") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if _is_comment_key(key):
                _validate_comment(item, location=f"{location}.{key}")
            else:
                _validate_comments(item, location=f"{location}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _validate_comments(item, location=f"{location}[{index}]")


def _object(
    value: Any,
    *,
    location: str,
    defaults: Mapping[str, Any],
    errors: list[dict[str, str]],
) -> dict[str, Any]:
    if not isinstance(value, dict):
        _record_error(errors, location, SettingsError(f"{location} must be a JSON object"))
        return deepcopy(dict(defaults))
    actual = {key for key in value if not _is_comment_key(key)}
    unknown = sorted(actual - set(defaults))
    for key in unknown:
        _record_error(
            errors,
            f"{location}.{key}",
            SettingsError(
                f"{location}.{key} is unknown",
                reason_code="settings_unknown_field",
            ),
        )
    return {key: value[key] if key in value else deepcopy(defaults[key]) for key in defaults}


def _read_value(
    value: Any,
    *,
    location: str,
    default: Any,
    parser: Callable[[Any], Any],
    errors: list[dict[str, str]],
) -> Any:
    try:
        return parser(value)
    except (SettingsError, TypeError, ValueError, RuntimeError) as exc:
        _record_error(errors, location, exc)
        try:
            return parser(deepcopy(default))
        except (SettingsError, TypeError, ValueError, RuntimeError) as default_exc:
            _record_error(errors, location, default_exc)
            return deepcopy(default)


def _absolute_string(
    value: Any,
    *,
    location: str,
    allow_none: bool,
    require_ascii: bool = False,
    environment: Mapping[str, str] | None = None,
) -> str | None:
    if value is None and allow_none:
        return None
    if not isinstance(value, str) or not value.strip():
        raise SettingsError(f"{location} must be an absolute path or null")
    if any(ord(character) < 32 for character in value):
        raise SettingsError(
            f"{location} contains an illegal control character",
            reason_code="settings_value_invalid",
        )
    raw = value.strip()
    effective_environment = os.environ if environment is None else environment
    if raw.casefold().startswith(_LOCALAPPDATA_REFERENCE.casefold()):
        suffix_with_separator = raw[len(_LOCALAPPDATA_REFERENCE) :]
        if suffix_with_separator and suffix_with_separator[0] not in "\\/":
            raise SettingsError(f"{location} contains an unsupported environment token")
        suffix = suffix_with_separator.lstrip("\\/")
        path = _local_appdata_root(effective_environment, None) / suffix.replace("\\", "/")
    elif raw.casefold().startswith(_PROGRAMDATA_REFERENCE.casefold()):
        suffix_with_separator = raw[len(_PROGRAMDATA_REFERENCE) :]
        if suffix_with_separator and suffix_with_separator[0] not in "\\/":
            raise SettingsError(f"{location} contains an unsupported environment token")
        suffix = suffix_with_separator.lstrip("\\/")
        path = _program_data_root(effective_environment, None) / suffix.replace("\\", "/")
    else:
        path = Path(raw).expanduser()
    if not path.is_absolute():
        raise SettingsError(f"{location} must be an absolute path")
    if require_ascii and not str(path).isascii():
        raise SettingsError(
            f"{location} must contain ASCII characters only",
            reason_code="settings_value_invalid",
        )
    return str(path)


def _parse_profile(value: Any) -> str:
    if not isinstance(value, str) or value.strip().casefold() not in _PROFILE_NAMES:
        raise SettingsError(
            f"settings.profile.name must be one of {sorted(_PROFILE_NAMES)}",
            reason_code="settings_value_invalid",
        )
    return value.strip().casefold()


def _parse_schema_version(value: Any) -> str:
    if value not in SETTINGS_READABLE_VERSIONS:
        raise SettingsError(
            "settings.schema_version is unsupported",
            reason_code="settings_value_invalid",
        )
    return SETTINGS_VERSION


def _parse_gui_language(value: Any) -> str:
    normalized = value.strip().casefold().replace("_", "-") if isinstance(value, str) else None
    if normalized not in GUI_LANGUAGES:
        raise SettingsError(
            f"settings.gui.language must be one of {list(GUI_LANGUAGES)}",
            reason_code="settings_value_invalid",
        )
    return normalized


def _parse_gui_scale(value: Any) -> str:
    normalized = value.strip().casefold() if isinstance(value, str) else None
    if normalized not in GUI_SCALES:
        raise SettingsError(
            f"settings.gui.scale must be one of {list(GUI_SCALES)}",
            reason_code="settings_value_invalid",
        )
    return normalized


TRANSPORT_MODES = ("python", "shim")


def _parse_transport(value: Any) -> str:
    normalized = value.strip().casefold() if isinstance(value, str) else None
    if normalized not in TRANSPORT_MODES:
        raise SettingsError(
            f"settings.transport must be one of {list(TRANSPORT_MODES)}",
            reason_code="settings_value_invalid",
        )
    return normalized


def _parse_shim_path(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise SettingsError(
            "settings.shim_binary.path must be a non-empty absolute path",
            reason_code="settings_value_invalid",
        )
    from pathlib import Path

    if not Path(value).is_absolute():
        raise SettingsError(
            "settings.shim_binary.path must be an absolute path",
            reason_code="settings_value_invalid",
        )
    return value


def _parse_digest(value: Any, location: str) -> str:
    """Return one SHA-256 digest as 64 lowercase hex characters."""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or not all(character in "0123456789abcdef" for character in value.casefold())
    ):
        raise SettingsError(
            f"{location} must be 64 lowercase hex characters",
            reason_code="settings_value_invalid",
        )
    return value.casefold()


def _parse_shim_sha256(value: Any) -> str | None:
    if value is None:
        return None
    return _parse_digest(value, "settings.shim_binary.sha256")


_SHIM_VERSION_PATTERN = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.]+)?")
_SHIM_PLATFORM_PATTERN = re.compile(r"[a-z0-9_]+(?:-[a-z0-9_]+){2,3}")


def _parse_shim_version(value: Any) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or len(value) > 64
        or _SHIM_VERSION_PATTERN.fullmatch(value) is None
    ):
        raise SettingsError(
            "settings.shim_binary.version must be a release version such as 0.8.2",
            reason_code="settings_value_invalid",
        )
    return value


def _parse_shim_platform(value: Any) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or len(value) > 64
        or _SHIM_PLATFORM_PATTERN.fullmatch(value) is None
    ):
        raise SettingsError(
            "settings.shim_binary.platform must be a target triple such as x86_64-pc-windows-msvc",
            reason_code="settings_value_invalid",
        )
    return value


SHIM_SOURCE_KINDS = ("github_release", "manual")
SHIM_SOURCE_FIELDS = ("kind", "repository", "tag", "asset", "digest", "verified_at")
_SHIM_SOURCE_TEXT_LIMIT = 256


def empty_shim_source() -> dict[str, str | None]:
    """Return the provenance of a SHA-256 that records where none came from."""
    return {name: None for name in SHIM_SOURCE_FIELDS}


def _parse_shim_source(value: Any) -> dict[str, str | None]:
    """Return where the trusted shim SHA-256 came from.

    The result has one entry per field in every case. A document without a
    provenance and a document with one therefore have the same shape.
    """
    location = "settings.shim_binary.source"
    if value is None:
        return empty_shim_source()
    if not isinstance(value, dict):
        raise SettingsError(
            f"{location} must be a JSON object or null",
            reason_code="settings_value_invalid",
        )
    unknown = sorted(
        key for key in value if not _is_comment_key(key) and key not in SHIM_SOURCE_FIELDS
    )
    if unknown:
        raise SettingsError(
            f"{location} has unknown fields {unknown}", reason_code="settings_unknown_field"
        )
    source = empty_shim_source()
    for name in SHIM_SOURCE_FIELDS:
        item = value.get(name)
        if item is None:
            continue
        if (
            not isinstance(item, str)
            or not item.strip()
            or len(item) > _SHIM_SOURCE_TEXT_LIMIT
            or any(ord(character) < 32 for character in item)
        ):
            raise SettingsError(
                f"{location}.{name} must be a non-empty string or null",
                reason_code="settings_value_invalid",
            )
        source[name] = item.strip()
    kind = source["kind"]
    if kind is not None and kind not in SHIM_SOURCE_KINDS:
        raise SettingsError(
            f"{location}.kind must be one of {list(SHIM_SOURCE_KINDS)}",
            reason_code="settings_value_invalid",
        )
    if kind is None and any(source[name] is not None for name in SHIM_SOURCE_FIELDS[1:]):
        raise SettingsError(
            f"{location}.kind is required when the source records other fields",
            reason_code="settings_value_invalid",
        )
    if kind == "github_release" and any(
        source[name] is None for name in ("repository", "tag", "asset")
    ):
        raise SettingsError(
            f"{location} with kind 'github_release' requires repository, tag and asset",
            reason_code="settings_value_invalid",
        )
    if source["digest"] is not None:
        source["digest"] = _parse_digest(source["digest"], f"{location}.digest")
    return source


def _parse_python_executable(value: Any) -> str | None:
    """Return one literal absolute path, or None.

    The standalone launcher reads this value without Python, so it cannot
    expand an environment reference or a home-directory shorthand. The
    Settings GUI records the interpreter it runs on as a literal path.
    """
    location = "settings.python.executable"
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
        or any(ord(character) < 32 for character in value)
        or "%" in value
        or value.startswith("~")
    ):
        raise SettingsError(
            f"{location} must be one literal absolute path without environment "
            "references, or null",
            reason_code="settings_value_invalid",
        )
    from pathlib import Path

    if not Path(value).is_absolute():
        raise SettingsError(
            f"{location} must be an absolute path",
            reason_code="settings_value_invalid",
        )
    return value


def is_concrete_runtime_path(value: Any) -> bool:
    """Return whether a raw runtime path needs no expansion to compare.

    Shim transport resolves its ownership domain without Python. Both
    entry points therefore need one literal absolute ASCII path: no
    environment reference, no home-directory shorthand, no surrounding
    whitespace, and no control characters.
    """
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if any(ord(character) < 32 for character in value) or not value.isascii():
        return False
    if "%" in value or value.startswith("~"):
        return False
    return Path(value).is_absolute()


def _migrate_legacy_document(document: Any) -> Any:
    """Return one pure current-shape view of a readable legacy document."""
    if not isinstance(document, dict):
        return document
    migrated = deepcopy(document)
    raw_version = migrated.get("schema_version")
    profile = migrated.get("profile")
    raw_profile = profile.get("name") if isinstance(profile, dict) else None
    normalized_profile = raw_profile.strip().casefold() if isinstance(raw_profile, str) else None

    def migration_group(name: str) -> dict:
        value = migrated.get(name)
        if isinstance(value, dict):
            return value
        if name in migrated:
            # Keep malformed values visible to `_object` so it can report them.
            return {}
        migrated[name] = {}
        return migrated[name]

    semantic = migration_group("semantic_docs")
    lexical_docs = migration_group("lexical_docs")
    manuals = migration_group("manuals")
    shared = migration_group("shared_server")
    model_manager = migration_group("model_manager")
    if "model_manager" not in document:
        # A migrated file predates the Model Manager gate, so it gets the
        # default rather than inheriting any other feature's state.
        model_manager["enabled"] = False

    if normalized_profile == "semantic_docs":
        migrated.setdefault("profile", {})["name"] = "core"
        # A user-supplied explicit false is an opt-out and must survive
        # migration. The legacy profile only supplies a default.
        semantic.setdefault("enabled", True)
    elif normalized_profile == "desktop_shared":
        migrated.setdefault("profile", {})["name"] = "core"
        shared.setdefault("enabled", True)
    elif normalized_profile == "full" and raw_version in (None, "1.0.0", "1.1.0"):
        semantic.setdefault("enabled", True)
    else:
        semantic.setdefault("enabled", False)
    if raw_version in (None, "1.0.0", "1.1.0", "1.2.0"):
        semantic_index = semantic.pop("lexical_index", None)
        manual_index = manuals.pop("lexical_index", None)
        legacy_index = semantic_index if semantic_index is not None else manual_index
        legacy_enabled = manuals.pop("enabled", None)
        legacy_root = manuals.pop("pdf_root", None)
        lexical_docs.setdefault("enabled", False if legacy_enabled is None else legacy_enabled)
        lexical_docs.setdefault("index_path", legacy_index)
        manuals.setdefault("root", legacy_root)
    return migrated


def _parse_bool(value: Any, *, location: str) -> bool:
    if not isinstance(value, bool):
        raise SettingsError(
            f"{location} must be a JSON boolean",
            reason_code="settings_value_invalid",
        )
    return value


def _parse_roots(value: Any, *, environment: Mapping[str, str] | None = None) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise SettingsError(
            "settings.paths.model_read_roots must be a JSON string list",
            reason_code="settings_value_invalid",
        )
    result: list[str] = []
    for index, item in enumerate(value):
        normalized = _absolute_string(
            item,
            location=f"settings.paths.model_read_roots[{index}]",
            allow_none=False,
            environment=environment,
        )
        if normalized is None:
            raise SettingsError("model read roots cannot contain null values")
        result.append(normalized)
    if len({os.path.normcase(item) for item in result}) != len(result):
        raise SettingsError(
            "settings.paths.model_read_roots must not contain duplicates",
            reason_code="settings_value_invalid",
        )
    return result


def _parse_owner(value: Any) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 256
        or any(ord(character) < 32 for character in value)
    ):
        raise SettingsError(
            "settings.ownership.owner must be a bounded string or null",
            reason_code="settings_value_invalid",
        )
    return value.strip()


def _normalize(
    document: Any,
    *,
    errors: list[dict[str, str]],
    environment: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    defaults = _DEFAULT_SETTINGS
    if os.name != "nt":
        try:
            defaults = default_settings_document(environ=environment)
        except (OSError, RuntimeError, SettingsError) as exc:
            needs_path_defaults = not isinstance(document, dict) or any(
                not isinstance(document.get(group), dict)
                or field not in document[group]
                or document[group][field] == _DEFAULT_SETTINGS[group][field]
                for group, field in (
                    ("runtime", "directory"),
                    ("paths", "model_read_roots"),
                    ("paths", "artifact_write_root"),
                )
            )
            if needs_path_defaults:
                _record_error(errors, "settings.environment", exc)
            defaults = deepcopy(_DEFAULT_SETTINGS)
        if isinstance(document, dict):
            document = deepcopy(document)
            for group, field in (
                ("runtime", "directory"),
                ("paths", "model_read_roots"),
                ("paths", "artifact_write_root"),
            ):
                supplied = document.get(group)
                if (
                    isinstance(supplied, dict)
                    and supplied.get(field) == _DEFAULT_SETTINGS[group][field]
                ):
                    supplied[field] = deepcopy(defaults[group][field])
    document = _migrate_legacy_document(document)
    if not isinstance(document, dict):
        _record_error(
            errors,
            "settings",
            SettingsError("settings.json must contain a JSON object"),
        )
        document = {}
    try:
        _validate_comments(document)
    except SettingsError as exc:
        _record_error(errors, "settings.comments", exc)

    top = _object(document, location="settings", defaults=defaults, errors=errors)
    schema_name = _read_value(
        top["schema_name"],
        location="settings.schema_name",
        default=SETTINGS_SCHEMA,
        parser=lambda value: (
            value
            if value == SETTINGS_SCHEMA
            else (_ for _ in ()).throw(
                SettingsError(
                    "settings.schema_name is unsupported", reason_code="settings_value_invalid"
                )
            )
        ),
        errors=errors,
    )
    schema_version = _read_value(
        top["schema_version"],
        location="settings.schema_version",
        default=SETTINGS_VERSION,
        parser=_parse_schema_version,
        errors=errors,
    )

    profile = _object(
        top["profile"],
        location="settings.profile",
        defaults=defaults["profile"],
        errors=errors,
    )
    name = _read_value(
        profile["name"],
        location="settings.profile.name",
        default=defaults["profile"]["name"],
        parser=_parse_profile,
        errors=errors,
    )

    runtime = _object(
        top["runtime"],
        location="settings.runtime",
        defaults=defaults["runtime"],
        errors=errors,
    )
    runtime_dir = _read_value(
        runtime["directory"],
        location="settings.runtime.directory",
        default=defaults["runtime"]["directory"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.runtime.directory",
            allow_none=True,
            require_ascii=True,
            environment=environment,
        ),
        errors=errors,
    )
    jobs_dir = _read_value(
        runtime["jobs_directory"],
        location="settings.runtime.jobs_directory",
        default=defaults["runtime"]["jobs_directory"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.runtime.jobs_directory",
            allow_none=True,
            require_ascii=True,
            environment=environment,
        ),
        errors=errors,
    )

    paths = _object(
        top["paths"],
        location="settings.paths",
        defaults=defaults["paths"],
        errors=errors,
    )
    normalized_roots = _read_value(
        paths["model_read_roots"],
        location="settings.paths.model_read_roots",
        default=defaults["paths"]["model_read_roots"],
        parser=lambda value: _parse_roots(value, environment=environment),
        errors=errors,
    )
    artifact_root = _read_value(
        paths["artifact_write_root"],
        location="settings.paths.artifact_write_root",
        default=defaults["paths"]["artifact_write_root"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.paths.artifact_write_root",
            allow_none=True,
            require_ascii=True,
            environment=environment,
        ),
        errors=errors,
    )

    shared = _object(
        top["shared_server"],
        location="settings.shared_server",
        defaults=defaults["shared_server"],
        errors=errors,
    )
    discovery = _object(
        top["discovery"],
        location="settings.discovery",
        defaults=defaults["discovery"],
        errors=errors,
    )
    discovery_pagination_enabled = _read_value(
        discovery["pagination_enabled"],
        location="settings.discovery.pagination_enabled",
        default=defaults["discovery"]["pagination_enabled"],
        parser=lambda value: _parse_bool(value, location="settings.discovery.pagination_enabled"),
        errors=errors,
    )
    shared_enabled = _read_value(
        shared["enabled"],
        location="settings.shared_server.enabled",
        default=defaults["shared_server"]["enabled"],
        parser=lambda value: _parse_bool(value, location="settings.shared_server.enabled"),
        errors=errors,
    )

    # The Model Manager is independently switchable, like the other optional
    # features. `enabled` turns the surface on; `upload_enabled` separately
    # permits saving back to the manager, so opening, running, and downloading
    # stay available while writes are refused.
    model_manager = _object(
        top["model_manager"],
        location="settings.model_manager",
        defaults=defaults["model_manager"],
        errors=errors,
    )
    model_manager_enabled = _read_value(
        model_manager["enabled"],
        location="settings.model_manager.enabled",
        default=defaults["model_manager"]["enabled"],
        parser=lambda value: _parse_bool(value, location="settings.model_manager.enabled"),
        errors=errors,
    )
    model_manager_upload_enabled = _read_value(
        model_manager["upload_enabled"],
        location="settings.model_manager.upload_enabled",
        default=defaults["model_manager"]["upload_enabled"],
        parser=lambda value: _parse_bool(value, location="settings.model_manager.upload_enabled"),
        errors=errors,
    )

    evidence = _object(
        top["evidence_integrity"],
        location="settings.evidence_integrity",
        defaults=defaults["evidence_integrity"],
        errors=errors,
    )
    checks = _object(
        evidence["checks"],
        location="settings.evidence_integrity.checks",
        defaults=defaults["evidence_integrity"]["checks"],
        errors=errors,
    )
    normalized_checks = {
        name: _read_value(
            checks[name],
            location=f"settings.evidence_integrity.checks.{name}",
            default=True,
            parser=lambda value, name=name: _parse_bool(
                value,
                location=f"settings.evidence_integrity.checks.{name}",
            ),
            errors=errors,
        )
        for name in _EVIDENCE_CHECKS
    }

    manuals = _object(
        top["manuals"],
        location="settings.manuals",
        defaults=defaults["manuals"],
        errors=errors,
    )
    manuals_root = _read_value(
        manuals["root"],
        location="settings.manuals.root",
        default=defaults["manuals"]["root"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.manuals.root",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )

    lexical_docs = _object(
        top["lexical_docs"],
        location="settings.lexical_docs",
        defaults=defaults["lexical_docs"],
        errors=errors,
    )
    lexical_docs_enabled = _read_value(
        lexical_docs["enabled"],
        location="settings.lexical_docs.enabled",
        default=defaults["lexical_docs"]["enabled"],
        parser=lambda value: _parse_bool(value, location="settings.lexical_docs.enabled"),
        errors=errors,
    )
    lexical_index = _read_value(
        lexical_docs["index_path"],
        location="settings.lexical_docs.index_path",
        default=defaults["lexical_docs"]["index_path"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.lexical_docs.index_path",
            allow_none=True,
            require_ascii=True,
            environment=environment,
        ),
        errors=errors,
    )

    semantic = _object(
        top["semantic_docs"],
        location="settings.semantic_docs",
        defaults=defaults["semantic_docs"],
        errors=errors,
    )
    semantic_root = _read_value(
        semantic["root"],
        location="settings.semantic_docs.root",
        default=defaults["semantic_docs"]["root"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.semantic_docs.root",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )
    model_path = _read_value(
        semantic["model_path"],
        location="settings.semantic_docs.model_path",
        default=defaults["semantic_docs"]["model_path"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.semantic_docs.model_path",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )

    ownership = _object(
        top["ownership"],
        location="settings.ownership",
        defaults=defaults["ownership"],
        errors=errors,
    )
    owner = _read_value(
        ownership["owner"],
        location="settings.ownership.owner",
        default=defaults["ownership"]["owner"],
        parser=_parse_owner,
        errors=errors,
    )

    java = _object(
        top["java"],
        location="settings.java",
        defaults=defaults["java"],
        errors=errors,
    )
    java_home = _read_value(
        java["java_home"],
        location="settings.java.java_home",
        default=defaults["java"]["java_home"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.java.java_home",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )
    jdk_home = _read_value(
        java["jdk_home"],
        location="settings.java.jdk_home",
        default=defaults["java"]["jdk_home"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.java.jdk_home",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )

    comsol = _object(
        top["comsol"],
        location="settings.comsol",
        defaults=defaults["comsol"],
        errors=errors,
    )
    installation_root = _read_value(
        comsol["installation_root"],
        location="settings.comsol.installation_root",
        default=defaults["comsol"]["installation_root"],
        parser=lambda value: _absolute_string(
            value,
            location="settings.comsol.installation_root",
            allow_none=True,
            environment=environment,
        ),
        errors=errors,
    )

    gui = _object(
        top["gui"],
        location="settings.gui",
        defaults=defaults["gui"],
        errors=errors,
    )
    language = _read_value(
        gui["language"],
        location="settings.gui.language",
        default=defaults["gui"]["language"],
        parser=_parse_gui_language,
        errors=errors,
    )
    semantic_enabled = _read_value(
        semantic["enabled"],
        location="settings.semantic_docs.enabled",
        default=defaults["semantic_docs"]["enabled"],
        parser=lambda value: _parse_bool(value, location="settings.semantic_docs.enabled"),
        errors=errors,
    )
    scale = _read_value(
        gui["scale"],
        location="settings.gui.scale",
        default=defaults["gui"]["scale"],
        parser=_parse_gui_scale,
        errors=errors,
    )

    shim_binary = _object(
        top["shim_binary"],
        location="settings.shim_binary",
        defaults=defaults["shim_binary"],
        errors=errors,
    )
    shim_path = _read_value(
        shim_binary["path"],
        location="settings.shim_binary.path",
        default=defaults["shim_binary"]["path"],
        parser=_parse_shim_path,
        errors=errors,
    )
    shim_sha256 = _read_value(
        shim_binary["sha256"],
        location="settings.shim_binary.sha256",
        default=defaults["shim_binary"]["sha256"],
        parser=_parse_shim_sha256,
        errors=errors,
    )
    shim_version = _read_value(
        shim_binary["version"],
        location="settings.shim_binary.version",
        default=defaults["shim_binary"]["version"],
        parser=_parse_shim_version,
        errors=errors,
    )
    shim_platform = _read_value(
        shim_binary["platform"],
        location="settings.shim_binary.platform",
        default=defaults["shim_binary"]["platform"],
        parser=_parse_shim_platform,
        errors=errors,
    )
    shim_source = _read_value(
        shim_binary["source"],
        location="settings.shim_binary.source",
        default=defaults["shim_binary"]["source"],
        parser=_parse_shim_source,
        errors=errors,
    )
    python = _object(
        top["python"],
        location="settings.python",
        defaults=defaults["python"],
        errors=errors,
    )
    python_executable = _read_value(
        python["executable"],
        location="settings.python.executable",
        default=defaults["python"]["executable"],
        parser=_parse_python_executable,
        errors=errors,
    )
    transport = _read_value(
        top["transport"],
        location="settings.transport",
        default=defaults["transport"],
        parser=_parse_transport,
        errors=errors,
    )
    # The provenance describes one digest. When the selected SHA-256 is another
    # digest, the provenance no longer says where the selection came from, so
    # it is cleared and reported instead of staying beside a value it does not
    # describe. The binary identity itself (path, SHA-256, version, platform)
    # stays as selected.
    if (
        shim_source["digest"] is not None
        and shim_sha256 is not None
        and shim_source["digest"] != shim_sha256
    ):
        _record_error(
            errors,
            "settings.shim_binary.source.digest",
            SettingsError(
                "settings.shim_binary.source.digest must equal settings.shim_binary.sha256; "
                "the recorded provenance was cleared",
                reason_code="settings_value_invalid",
            ),
        )
        shim_source = empty_shim_source()
    if transport == "shim" and (
        shim_path is None or shim_sha256 is None or shim_version is None or shim_platform is None
    ):
        raise SettingsError(
            "settings.transport 'shim' requires settings.shim_binary.path, "
            "settings.shim_binary.sha256, settings.shim_binary.version and "
            "settings.shim_binary.platform to be set",
            reason_code="transport_setting_invalid",
        )
    if transport == "shim" and not is_concrete_runtime_path(runtime["directory"]):
        raise SettingsError(
            "settings.transport 'shim' requires settings.runtime.directory to be "
            "one literal absolute ASCII path without environment references",
            reason_code="transport_setting_invalid",
        )

    return {
        "schema_name": schema_name,
        "schema_version": schema_version,
        "profile": {"name": name},
        "runtime": {"directory": runtime_dir, "jobs_directory": jobs_dir},
        "paths": {
            "model_read_roots": normalized_roots,
            "artifact_write_root": artifact_root,
        },
        "shared_server": {"enabled": shared_enabled},
        "discovery": {"pagination_enabled": discovery_pagination_enabled},
        "model_manager": {
            "enabled": model_manager_enabled,
            "upload_enabled": model_manager_upload_enabled,
        },
        "evidence_integrity": {"checks": normalized_checks},
        "manuals": {"root": manuals_root},
        "lexical_docs": {
            "enabled": lexical_docs_enabled,
            "index_path": lexical_index,
        },
        "semantic_docs": {
            "enabled": semantic_enabled,
            "root": semantic_root,
            "model_path": model_path,
        },
        "ownership": {"owner": owner},
        "java": {"java_home": java_home, "jdk_home": jdk_home},
        "comsol": {"installation_root": installation_root},
        "transport": transport,
        "shim_binary": {
            "path": shim_path,
            "sha256": shim_sha256,
            "version": shim_version,
            "platform": shim_platform,
            "source": shim_source,
        },
        "python": {"executable": python_executable},
        "gui": {"language": language, "scale": scale},
    }


def _validate_file(path: Path) -> Path:
    if not path.is_absolute():
        raise SettingsError(f"{SETTINGS_PATH_ENV} must be an absolute path")
    if any(
        candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)()
        for candidate in (path, *path.parents)
    ):
        raise SettingsError("settings.json path must not contain a link or junction")
    resolved = path.resolve(strict=True)
    is_junction = getattr(path, "is_junction", lambda: False)
    if path.is_symlink() or is_junction() or not resolved.is_file():
        raise SettingsError("settings.json must be a regular non-link file")
    return resolved


def _local_appdata_root(
    environment: Mapping[str, str],
    local_appdata: Path | str | None,
) -> Path:
    raw = local_appdata if local_appdata is not None else environment.get(LOCALAPPDATA_ENV)
    if raw is None:
        raw = Path.home() / "AppData" / "Local"
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise SettingsError(f"{LOCALAPPDATA_ENV} must be an absolute path")
    return path.resolve(strict=False)


def _program_data_root(
    environment: Mapping[str, str],
    program_data: Path | str | None,
) -> Path:
    raw = program_data if program_data is not None else environment.get(PROGRAMDATA_ENV)
    if raw is None:
        raw = environment.get("ALLUSERSPROFILE")
    if raw is None:
        system_root = Path(environment.get("SystemRoot", Path.cwd().anchor))
        raw = Path(system_root.anchor) / "ProgramData"
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise SettingsError(f"{PROGRAMDATA_ENV} must be an absolute path")
    path = path.resolve(strict=False)
    if not str(path).isascii():
        raise SettingsError(f"{PROGRAMDATA_ENV} must contain ASCII characters only")
    return path


def default_settings_document(
    *,
    user_root: Path | str | None = None,
    program_root: Path | str | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return canonical Unicode-safe user and ASCII-safe machine defaults."""
    environment = os.environ if environ is None else environ
    if os.name != "nt":
        from comsol_mcp.xdg_paths import project_path

        try:
            data_root = project_path("data", environment)
            state_root = project_path("state", environment)
        except ValueError as exc:
            raise SettingsError(str(exc)) from exc
        local_root = data_root if user_root is None else Path(user_root).expanduser()
        machine_root = state_root if program_root is None else Path(program_root).expanduser()
        if not local_root.is_absolute() or not machine_root.is_absolute():
            raise SettingsError("default settings roots must be absolute paths")
        if not str(machine_root).isascii() or not str(data_root / "artifacts").isascii():
            raise SettingsError(
                "default runtime and artifact roots must contain ASCII characters only"
            )
        document = deepcopy(_DEFAULT_SETTINGS)
        document["runtime"]["directory"] = str(machine_root / "runtime")
        document["paths"]["model_read_roots"] = [str(local_root / "models")]
        document["paths"]["artifact_write_root"] = str(
            data_root / "artifacts" if program_root is None else machine_root / "artifacts"
        )
        return document
    local_root = (
        _local_appdata_root(environment, None) / _DEFAULT_USER_DIR
        if user_root is None
        else Path(user_root).expanduser()
    )
    if not local_root.is_absolute():
        raise SettingsError("default settings user root must be an absolute path")
    machine_root = (
        _program_data_root(environment, None) / _DEFAULT_USER_DIR
        if program_root is None
        else Path(program_root).expanduser()
    )
    if not machine_root.is_absolute():
        raise SettingsError("default settings program root must be an absolute path")
    if not str(machine_root).isascii():
        raise SettingsError("default settings program root must contain ASCII characters only")
    document = deepcopy(_DEFAULT_SETTINGS)
    document["runtime"]["directory"] = str(machine_root / "runtime")
    document["paths"]["model_read_roots"] = [str(local_root / "models")]
    document["paths"]["artifact_write_root"] = str(machine_root / "artifacts")
    return document


def resolve_settings_location(
    environ: Mapping[str, str] | None = None,
    *,
    source_settings_path: Path | None = None,
    bundled_settings_path: Path | None = None,
    local_appdata: Path | str | None = None,
) -> SettingsLocation:
    """Resolve the effective read source and persistent writable target."""
    environment = os.environ if environ is None else environ
    configured = environment.get(SETTINGS_PATH_ENV)
    if configured:
        target = Path(configured).expanduser()
        if not target.is_absolute():
            raise SettingsError(f"{SETTINGS_PATH_ENV} must be an absolute path")
        normalized = _validate_file(target) if target.exists() else target.resolve(strict=False)
        return SettingsLocation(
            path=normalized,
            writable_path=normalized,
            source="explicit_settings",
            setup_required=not target.exists(),
        )

    source = source_settings_path or (Path(__file__).resolve().parents[1] / "settings.json")
    if source.is_file():
        normalized = _validate_file(source)
        return SettingsLocation(
            path=normalized,
            writable_path=normalized,
            source="source_settings",
            setup_required=False,
        )

    if os.name == "nt" or local_appdata is not None:
        user_target = (
            _local_appdata_root(environment, local_appdata) / _DEFAULT_USER_DIR / "settings.json"
        )
    else:
        from comsol_mcp.xdg_paths import project_path

        try:
            user_target = project_path("config", environment) / "settings.json"
        except ValueError as exc:
            raise SettingsError(str(exc)) from exc
    if user_target.is_file():
        normalized = _validate_file(user_target)
        return SettingsLocation(
            path=normalized,
            writable_path=normalized,
            source="user_settings",
            setup_required=False,
        )

    bundled = bundled_settings_path or (Path(__file__).resolve().parent / "settings.json")
    normalized_bundled = _validate_file(bundled)
    return SettingsLocation(
        path=normalized_bundled,
        writable_path=user_target,
        source="bundled_template",
        setup_required=True,
    )


def default_settings_path(environ: Mapping[str, str] | None = None) -> Path:
    """Locate the effective settings read source."""
    location = resolve_settings_location(environ)
    return _validate_file(location.path)


def _report_error(error: Exception, *, location: str = "settings") -> dict[str, str]:
    return {
        "path": location,
        "reason_code": getattr(error, "reason_code", "settings_invalid"),
        "error_type": type(error).__name__,
        "message": str(error)[:512],
    }


def _defaults_with_errors(
    environment: Mapping[str, str],
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    try:
        return default_settings_document(environ=environment), []
    except (OSError, RuntimeError, SettingsError) as exc:
        return deepcopy(_DEFAULT_SETTINGS), [_report_error(exc)]


def _fallback_report(error: Exception, environment: Mapping[str, str]) -> dict[str, Any]:
    defaults, default_errors = _defaults_with_errors(environment)
    return {"settings": defaults, "errors": [_report_error(error), *default_errors]}


def settings_report_from_bytes(
    raw: bytes,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Validate one exact settings byte snapshot without reading the filesystem."""
    environment = os.environ if environ is None else environ
    if not raw or len(raw) > MAX_SETTINGS_BYTES:
        return _fallback_report(
            SettingsError(
                f"settings.json must contain 1..{MAX_SETTINGS_BYTES} bytes",
                reason_code="settings_size_invalid",
            ),
            environment,
        )
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except UnicodeDecodeError:
        return _fallback_report(
            SettingsError("settings.json must be UTF-8", reason_code="settings_encoding_invalid"),
            environment,
        )
    except json.JSONDecodeError, _DuplicateJsonKey:
        return _fallback_report(
            SettingsError(
                "settings.json contains invalid or duplicate JSON",
                reason_code="settings_json_invalid",
            ),
            environment,
        )
    except RecursionError as exc:
        return _fallback_report(exc, environment)
    try:
        return normalize_settings_document(document, environ=environment)
    except RecursionError as exc:
        return _fallback_report(exc, environment)


def load_settings_report(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Load settings and return safe defaults plus bounded validation errors."""
    environment = os.environ if environ is None else environ
    try:
        path = default_settings_path(environ)
        raw = read_file_bytes_bounded(path, max_bytes=MAX_SETTINGS_BYTES)
    except ValueError as exc:
        if "reading limit" in str(exc):
            return _fallback_report(
                SettingsError(
                    f"settings.json must contain 1..{MAX_SETTINGS_BYTES} bytes",
                    reason_code="settings_size_invalid",
                ),
                environment,
            )
        return _fallback_report(exc, environment)
    except (OSError, RuntimeError, SettingsError) as exc:
        return _fallback_report(exc, environment)
    return settings_report_from_bytes(raw, environment)


@dataclass(frozen=True)
class SettingsSnapshot:
    """One settings read: its location, exact bytes, digest and validation.

    Startup validation, ownership-domain resolution and host admission all
    quote this one snapshot, so a file change in between is detectable by
    comparing digests instead of being silently mixed across reads.
    """

    location: SettingsLocation
    raw: bytes | None
    sha256: str | None
    report: dict[str, Any]

    @property
    def path(self) -> Path:
        return self.location.path

    @property
    def settings(self) -> dict[str, Any]:
        return self.report["settings"]

    @property
    def errors(self) -> list[dict[str, str]]:
        return self.report["errors"]

    def identity(self) -> dict[str, Any]:
        return {"path": str(self.location.path), "sha256": self.sha256}


def read_settings_digest(path: Path) -> str | None:
    """Return the SHA-256 of one settings file, or None when it is absent."""
    try:
        raw = read_file_bytes_bounded(path, max_bytes=MAX_SETTINGS_BYTES)
    except FileNotFoundError:
        return None
    return hashlib.sha256(raw).hexdigest()


def load_settings_snapshot(environ: Mapping[str, str] | None = None) -> SettingsSnapshot:
    """Read the effective settings file once and validate those exact bytes.

    Raises SettingsError when the location cannot be resolved or the file
    exists but cannot be read; callers that need fail-closed startup treat
    that as unverifiable configuration.
    """
    environment = os.environ if environ is None else environ
    location = resolve_settings_location(environ)
    try:
        raw = read_file_bytes_bounded(location.path, max_bytes=MAX_SETTINGS_BYTES)
    except FileNotFoundError:
        report = load_settings_report(environ)
        return SettingsSnapshot(location=location, raw=None, sha256=None, report=report)
    except (OSError, ValueError) as exc:
        raise SettingsError(
            f"settings file {location.path} cannot be read: {exc}",
            reason_code="settings_unreadable",
        ) from exc
    report = settings_report_from_bytes(raw, environment)
    return SettingsSnapshot(
        location=location,
        raw=raw,
        sha256=hashlib.sha256(raw).hexdigest(),
        report=report,
    )


def normalize_settings_document(
    document: Any,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Normalize one decoded document without reading or writing the filesystem."""
    errors: list[dict[str, str]] = []
    settings = _normalize(document, errors=errors, environment=environ)
    return {"settings": settings, "errors": errors}


def serialize_settings_document(document: Any) -> bytes:
    """Return canonical writable UTF-8 bytes or reject the complete document."""
    report = normalize_settings_document(document)
    if report["errors"]:
        raise SettingsError(
            "settings document contains invalid values",
            reason_code="settings_value_invalid",
        )
    raw = (json.dumps(report["settings"], ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if not raw or len(raw) > MAX_SETTINGS_BYTES:
        raise SettingsError(
            f"settings document must contain 1..{MAX_SETTINGS_BYTES} bytes",
            reason_code="settings_size_invalid",
        )
    return raw


def load_settings(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Load normalized settings; invalid entries use defaults and remain reportable."""
    return load_settings_report(environ)["settings"]


def settings_fingerprint(settings: Mapping[str, Any] | None = None) -> str:
    """Return the canonical settings hash without exposing local paths."""
    value = dict(settings) if settings is not None else load_settings()
    return canonical_sha256_v1(value)


def settings_status(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Return bounded settings state, including any default-fallback errors."""
    report = load_settings_report(environ)
    settings = report["settings"]
    errors = report["errors"]
    try:
        location = resolve_settings_location(environ)
        configuration_source = location.source
        setup_required = location.setup_required
    except OSError, RuntimeError, SettingsError:
        configuration_source = "unavailable"
        setup_required = True
    result = {
        "success": True,
        "schema_name": SETTINGS_SCHEMA,
        "schema_version": SETTINGS_VERSION,
        "configuration_state": "degraded" if errors else "valid",
        "settings_fingerprint_sha256": settings_fingerprint(settings),
        "settings_path_included": False,
        "settings_path_environment_variable": SETTINGS_PATH_ENV,
        "configuration_source": configuration_source,
        "setup_required": setup_required,
        "setup_methods": ["settings.start", "agent_edit"],
        "restart_required_after_change": True,
        "defaults_used_for_invalid_or_missing_entries": bool(errors),
        "settings_errors": errors,
        "legacy_environment_overrides_supported": True,
        "legacy_environment_overrides_documented": True,
    }
    if errors:
        result["reason_code"] = errors[0]["reason_code"]
    return result


def settings_environment(
    environ: Mapping[str, str] | None = None,
    *,
    settings: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Return effective legacy-shaped values with project settings as defaults.

    ``settings`` lets a caller that already validated one snapshot resolve
    from those exact values instead of reading the file again.
    """
    base = dict(os.environ if environ is None else environ)
    if settings is None:
        settings = load_settings(environ)

    def set_default(name: str, value: str | None) -> None:
        if value is not None and name not in base:
            base[name] = value

    set_default(PROFILE_ENV, settings["profile"]["name"])
    set_default(SHARED_SERVER_ENV, str(settings["shared_server"]["enabled"]).lower())
    set_default(
        DISCOVERY_PAGINATION_ENV,
        str(settings["discovery"]["pagination_enabled"]).lower(),
    )
    set_default(
        MODEL_MANAGER_ENABLED_ENV,
        str(settings["model_manager"]["enabled"]).lower(),
    )
    set_default(
        MODEL_MANAGER_UPLOAD_ENV,
        str(settings["model_manager"]["upload_enabled"]).lower(),
    )
    set_default(
        LEXICAL_DOCS_ENABLED_ENV,
        str(settings["lexical_docs"]["enabled"]).lower(),
    )
    set_default(SEMANTIC_ENABLED_ENV, str(settings["semantic_docs"]["enabled"]).lower())
    set_default(RUNTIME_ENV, settings["runtime"]["directory"])
    set_default(JOBS_ENV, settings["runtime"]["jobs_directory"])
    roots = settings["paths"]["model_read_roots"]
    set_default(MODEL_READ_ROOTS_ENV, os.pathsep.join(roots) if roots else None)
    set_default(ARTIFACT_WRITE_ROOT_ENV, settings["paths"]["artifact_write_root"])
    set_default(OWNER_ENV, settings["ownership"]["owner"])
    set_default(MANUALS_ROOT_ENV, settings["manuals"]["root"])
    set_default(LEXICAL_DOCS_INDEX_ENV, settings["lexical_docs"]["index_path"])
    set_default(SEMANTIC_ROOT_ENV, settings["semantic_docs"]["root"])
    set_default(SEMANTIC_LEXICAL_ENV, settings["lexical_docs"]["index_path"])
    set_default(SEMANTIC_MODEL_ENV, settings["semantic_docs"]["model_path"])
    set_default(JAVA_HOME_ENV, settings["java"]["java_home"])
    set_default(JDK_HOME_ENV, settings["java"]["jdk_home"])
    return base


def apply_java_settings(environ: Mapping[str, str] | None = None) -> None:
    """Apply only configured Java paths before a clientapi import/connection."""
    effective = settings_environment(environ)
    for name in (JAVA_HOME_ENV, JDK_HOME_ENV):
        value = effective.get(name)
        if value:
            os.environ[name] = value


__all__ = [
    "ARTIFACT_WRITE_ROOT_ENV",
    "GUI_LANGUAGES",
    "GUI_SCALES",
    "JOBS_ENV",
    "JAVA_HOME_ENV",
    "JDK_HOME_ENV",
    "LOCALAPPDATA_ENV",
    "LEXICAL_DOCS_ENABLED_ENV",
    "LEXICAL_DOCS_INDEX_ENV",
    "MANUALS_ROOT_ENV",
    "PROGRAMDATA_ENV",
    "MODEL_READ_ROOTS_ENV",
    "OWNER_ENV",
    "PROFILE_ENV",
    "RUNTIME_ENV",
    "SEMANTIC_LEXICAL_ENV",
    "SEMANTIC_ENABLED_ENV",
    "SEMANTIC_MODEL_ENV",
    "SEMANTIC_ROOT_ENV",
    "SETTINGS_PATH_ENV",
    "SETTINGS_SCHEMA",
    "SETTINGS_READABLE_VERSIONS",
    "SETTINGS_VERSION",
    "SHARED_SERVER_ENV",
    "MODEL_MANAGER_ENABLED_ENV",
    "MODEL_MANAGER_UPLOAD_ENV",
    "DISCOVERY_PAGINATION_ENV",
    "SettingsError",
    "SettingsLocation",
    "apply_java_settings",
    "default_settings_path",
    "default_settings_document",
    "load_settings",
    "load_settings_report",
    "normalize_settings_document",
    "resolve_settings_location",
    "serialize_settings_document",
    "settings_environment",
    "settings_fingerprint",
    "settings_status",
    "SettingsSnapshot",
    "is_concrete_runtime_path",
    "load_settings_snapshot",
    "read_settings_digest",
    "settings_report_from_bytes",
]
