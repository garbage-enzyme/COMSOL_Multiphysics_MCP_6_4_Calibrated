"""Complete field descriptors and form-state validation."""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal, Mapping

from comsol_mcp.settings import GUI_LANGUAGES, GUI_SCALES, normalize_settings_document
from comsol_mcp.tools.profiles import PROFILE_NAMES

FieldKind = Literal[
    "readonly",
    "choice",
    "boolean",
    "directory",
    "file",
    "save_file",
    "roots",
    "text",
]
ASCII_PATH_FIELDS = frozenset(
    {
        "runtime.directory",
        "runtime.jobs_directory",
        "paths.artifact_write_root",
        "lexical_docs.index_path",
    }
)
PROFILE_HELP_IDS = {
    "core": (
        "Safety-first default for new users. It offers fewer operations, which lowers the "
        "risk of an unintended change. Choose it while learning or when you only need to "
        "open and inspect models, manage jobs, run careful single-point checks, or search manuals."
    ),
    "basic_fem": (
        "Recommended for most users. It covers ordinary FEM model building and result export, "
        "and includes tools for making a Windows standalone package. Choose it for general "
        "simulation work that does not need a specialist profile."
    ),
    "wave_optics": (
        "For optical and metasurface work. Adds materials, field review, Wave Optics checks, "
        "point audits, and staged parameter workflows to Core."
    ),
    "electro_chemistry": (
        "Isolated Electrochemistry Module profile. Adds electrochemistry discovery, "
        "interface creation, electrode reaction, and electrolyte tools to Core. These "
        "tools are not available in the default or Full profiles."
    ),
    "experimental": (
        "For testing extra helpers that are broader or less mature. Use it only when a required "
        "tool is missing from the safer profiles, and check every output carefully."
    ),
    "full": (
        "For old workflows that need nearly every tool. It keeps older broad path behavior and "
        "has weaker file containment. New users should not choose it."
    ),
    "comsolless_read_only": (
        "Offline model inspection for computers without COMSOL. Only solver-free read-only "
        "inspection tools are available; nothing here can start COMSOL or Java."
    ),
}
GUI_SCALE_HELP_ID = (
    "Size of text and controls. Following system display settings is recommended. "
    "Other choices are previewed immediately and saved for the next opening."
)
GUI_IMMEDIATE_FIELDS = frozenset({"gui.language", "gui.scale"})


@dataclass(frozen=True)
class FieldDescriptor:
    key: str
    tab: str
    kind: FieldKind
    nullable: bool = False
    choices: tuple[str, ...] = ()
    help_id: str = ""


FIELDS = (
    # Batch I*: schema identity rendered on the About tab (beside the
    # package version). The auto-field loop skips the "about" tab.
    FieldDescriptor(
        "schema_name",
        "about",
        "readonly",
        help_id="Settings schema identity.",
    ),
    FieldDescriptor(
        "schema_version",
        "about",
        "readonly",
        help_id="Settings schema version.",
    ),
    FieldDescriptor(
        "gui.language",
        "general",
        "choice",
        choices=GUI_LANGUAGES,
        help_id="Language used by this Settings window.",
    ),
    FieldDescriptor(
        "gui.scale",
        "general",
        "choice",
        choices=GUI_SCALES,
        help_id=GUI_SCALE_HELP_ID,
    ),
    FieldDescriptor(
        "profile.name",
        "profile",
        "choice",
        choices=tuple(PROFILE_NAMES),
        help_id=PROFILE_HELP_IDS["core"],
    ),
    FieldDescriptor(
        "runtime.directory",
        "runtime",
        "directory",
        True,
        help_id=(
            "Folder for working files and locks. Use an ASCII-only path. "
            "\nExample: %PROGRAMDATA%\\comsol_mcp\\runtime"
        ),
    ),
    FieldDescriptor(
        "runtime.jobs_directory",
        "runtime",
        "directory",
        True,
        help_id=(
            "Optional separate folder for resumable jobs. "
            "Leave it empty to use the runtime folder. "
            "\nExample: %PROGRAMDATA%\\comsol_mcp\\runtime\\jobs"
        ),
    ),
    FieldDescriptor(
        "paths.model_read_roots",
        "runtime",
        "roots",
        help_id=(
            "Folders where COMSOL MCP may read your .mph files. Chinese paths are supported. "
            "\nExample: %LOCALAPPDATA%\\comsol_mcp\\models"
        ),
    ),
    FieldDescriptor(
        "paths.artifact_write_root",
        "runtime",
        "directory",
        True,
        help_id=(
            "Folder where COMSOL MCP writes results and evidence. Use an ASCII-only path. "
            "\nExample: %PROGRAMDATA%\\comsol_mcp\\artifacts"
        ),
    ),
    FieldDescriptor(
        "comsol.installation_root",
        "comsol_java",
        "directory",
        True,
        help_id=(
            "Folder where COMSOL Multiphysics 6.4 is installed. "
            "\nExample: C:\\COMSOL64\\Multiphysics"
        ),
    ),
    FieldDescriptor(
        "java.java_home",
        "comsol_java",
        "directory",
        True,
        help_id=(
            "Java folder used by COMSOL. Auto-detect can fill this value. "
            "\nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre"
        ),
    ),
    FieldDescriptor(
        "java.jdk_home",
        "comsol_java",
        "directory",
        True,
        help_id=(
            "JDK folder used by COMSOL. Auto-detect can fill this value. "
            "\nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre"
        ),
    ),
    FieldDescriptor(
        "shared_server.enabled",
        "profile",
        "boolean",
        help_id=(
            "Enable optional interactive collaboration with a COMSOL Desktop connected to a "
            "local Server. This feature composes with every tool profile."
        ),
    ),
    FieldDescriptor(
        "discovery.pagination_enabled",
        "profile",
        "boolean",
        help_id=(
            "Experimental progressive tool-schema delivery. It is off by default and only "
            "changes discovery pagination; it does not enable tools or change permissions."
        ),
    ),
    FieldDescriptor(
        "model_manager.enabled",
        "profile",
        "boolean",
        help_id=(
            "Enable the COMSOL Model Manager tools for the selected profile. This is a "
            "separate optional feature and stays off unless you enable it here."
        ),
    ),
    FieldDescriptor(
        "model_manager.upload_enabled",
        "profile",
        "boolean",
        help_id=(
            "Allow saving a derived copy back to the COMSOL Model Manager. This is separate "
            "from shared Desktop collaboration. Opening, running, and downloading models "
            "work without it."
        ),
    ),
    FieldDescriptor(
        "evidence_integrity.checks.outcome_contract_validation",
        "evidence",
        "boolean",
        help_id="Check that execution results and scientific conclusions are reported separately.",
    ),
    FieldDescriptor(
        "evidence_integrity.checks.artifact_chain_verification",
        "evidence",
        "boolean",
        help_id="Check saved result files and their hashes.",
    ),
    FieldDescriptor(
        "evidence_integrity.checks.summary_claim_verification",
        "evidence",
        "boolean",
        help_id="Check that summary statements match the saved result values.",
    ),
    FieldDescriptor(
        "evidence_integrity.checks.producer_driver_compatibility",
        "evidence",
        "boolean",
        help_id="Check that a resumed job uses the same producer and driver.",
    ),
    FieldDescriptor(
        "lexical_docs.enabled",
        "docs",
        "boolean",
        help_id=(
            "Enable local keyword search for installed or copied PDF manuals. "
            "This is off by default because COMSOL manuals may not be installed."
        ),
    ),
    FieldDescriptor(
        "manuals.root",
        "docs",
        "directory",
        True,
        help_id=(
            "Folder scanned recursively when generating the manual index. "
            "Choose the folder containing the PDF manuals."
        ),
    ),
    FieldDescriptor(
        "lexical_docs.index_path",
        "docs",
        "save_file",
        True,
        help_id=(
            "SQLite FTS5/BM25 index used by manual_search. Enter an ASCII-only SQLite "
            "file or destination folder. A folder uses lexical_manuals.sqlite3."
        ),
    ),
    FieldDescriptor(
        "semantic_docs.enabled",
        "docs",
        "boolean",
        help_id=(
            "Enable optional semantic manual-search tools for the selected profile. "
            "This feature requires prepared local indexes and a search model."
        ),
    ),
    FieldDescriptor(
        "semantic_docs.root",
        "docs",
        "directory",
        True,
        help_id=(
            "Optional folder containing the prepared semantic vector index. "
            "It is independent from the SQLite lexical index."
        ),
    ),
    FieldDescriptor(
        "semantic_docs.model_path",
        "docs",
        "directory",
        True,
        help_id=(
            "Optional folder containing the local semantic-search model. "
            "\nExample: %LOCALAPPDATA%\\comsol_mcp\\semantic\\models"
        ),
    ),
    FieldDescriptor(
        "ownership.owner",
        "ownership",
        "text",
        True,
        help_id="Optional name that identifies who owns the COMSOL session.",
    ),
    # Transport selector: tracked for validation and save, but the tab
    # builds custom widgets (radio pair, identity fields, confirm button).
    # The auto-field loop in app.py skips this tab.
    FieldDescriptor(
        "transport",
        "transport",
        "choice",
        False,
        choices=("python", "shim"),
        help_id=(
            "One transport value. 'python' keeps the direct Python entry "
            "point. 'shim' opts into the Rust launcher."
        ),
    ),
    FieldDescriptor(
        "shim_binary.path",
        "transport",
        "text",
        True,
        help_id="Absolute path to the shim binary. Required when transport is 'shim'.",
    ),
    FieldDescriptor(
        "shim_binary.sha256",
        "transport",
        "text",
        True,
        help_id="Expected SHA-256 of the shim binary. Required when transport is 'shim'.",
    ),
    FieldDescriptor(
        "shim_binary.version",
        "transport",
        "text",
        True,
        help_id="Version the verified shim binary reports. Set by the switch confirmation.",
    ),
    FieldDescriptor(
        "shim_binary.platform",
        "transport",
        "text",
        True,
        help_id="Target triple the verified shim binary reports. Set by the switch confirmation.",
    ),
    FieldDescriptor(
        "python.executable",
        "transport",
        "file",
        True,
        help_id=(
            "Python interpreter that runs the server. The standalone launcher starts it. "
            "Leave it empty only when the client launch command names the interpreter."
        ),
    ),
    FieldDescriptor(
        "shim_binary.source.kind",
        "transport",
        "text",
        True,
        help_id="Where the trusted SHA-256 came from: a project release or a manual import.",
    ),
    FieldDescriptor(
        "shim_binary.source.repository",
        "transport",
        "text",
        True,
        help_id="Repository that published the release.",
    ),
    FieldDescriptor(
        "shim_binary.source.tag",
        "transport",
        "text",
        True,
        help_id="Release tag that published the asset.",
    ),
    FieldDescriptor(
        "shim_binary.source.asset",
        "transport",
        "text",
        True,
        help_id="Name of the release asset the SHA-256 belongs to.",
    ),
    FieldDescriptor(
        "shim_binary.source.digest",
        "transport",
        "text",
        True,
        help_id="Digest the source published. It equals the expected SHA-256.",
    ),
    FieldDescriptor(
        "shim_binary.source.verified_at",
        "transport",
        "text",
        True,
        help_id="When the source was last verified.",
    ),
)
FIELD_BY_KEY = {field.key: field for field in FIELDS}
# Keys whose widgets the transport tab builds by hand.
# Keys whose widgets are built by hand on custom tabs (transport, about).
# The auto-field loop skips these; validation still tracks them.
CUSTOM_TAB_KEYS = {
    "transport",
    "shim_binary.path",
    "shim_binary.sha256",
    "shim_binary.version",
    "shim_binary.platform",
    "python.executable",
    "shim_binary.source.kind",
    "shim_binary.source.repository",
    "shim_binary.source.tag",
    "shim_binary.source.asset",
    "shim_binary.source.digest",
    "shim_binary.source.verified_at",
}

# Human-readable field titles (batch I*). The key appears in grey at the
# start of the help text, not as the label. Titles are i18n-translated.
FIELD_TITLES = {
    "gui.language": "Language",
    "gui.scale": "Display Size",
    "profile.name": "Tool Profile",
    "shared_server.enabled": "Collaborative Editing",
    "discovery.pagination_enabled": "Progressive Tool Catalog",
    "model_manager.enabled": "Model Manager",
    "model_manager.upload_enabled": "Model Manager Upload",
    "runtime.directory": "Working Files Folder",
    "runtime.jobs_directory": "Resumable Jobs Folder",
    "paths.model_read_roots": "Model Read Folders",
    "paths.artifact_write_root": "Results Output Folder",
    "comsol.installation_root": "COMSOL Installation Folder",
    "java.java_home": "Java Runtime Folder",
    "java.jdk_home": "JDK Folder",
    "evidence_integrity.checks.outcome_contract_validation": "Outcome Contract Validation",
    "evidence_integrity.checks.artifact_chain_verification": "Artifact Chain Verification",
    "evidence_integrity.checks.summary_claim_verification": "Summary Claim Verification",
    "evidence_integrity.checks.producer_driver_compatibility": "Producer Driver Compatibility",
    "lexical_docs.enabled": "Keyword Manual Search",
    "manuals.root": "Manuals Folder",
    "lexical_docs.index_path": "Search Index File",
    "semantic_docs.enabled": "Semantic Manual Search",
    "semantic_docs.root": "Semantic Index Folder",
    "semantic_docs.model_path": "Semantic Model Folder",
    "ownership.owner": "Solver Owner Name",
}
TAB_IDS = (
    "general",
    "profile",
    "runtime",
    "transport",
    "comsol_java",
    "evidence",
    "docs",
    "ownership",
    "about",
)


def _field_error_message(key: str) -> str:
    field = FIELD_BY_KEY.get(key)
    if field is None:
        return "Enter a valid value for this setting."
    if key in ASCII_PATH_FIELDS:
        return "Enter an ASCII-only full path, or leave this setting empty."
    if field.kind in {"directory", "file", "roots"}:
        return (
            "Enter a valid absolute path or clear this setting."
            if field.nullable
            else "Enter a valid absolute path."
        )
    return "Enter a valid value for this setting."


def get_value(document: dict[str, Any], dotted: str) -> Any:
    value: Any = document
    for part in dotted.split("."):
        value = value[part]
    return value


def set_value(document: dict[str, Any], dotted: str, value: Any) -> None:
    target = document
    parts = dotted.split(".")
    for part in parts[:-1]:
        target = target[part]
    target[parts[-1]] = value


def leaf_keys(document: dict[str, Any], prefix: str = "") -> set[str]:
    result: set[str] = set()
    for key, value in document.items():
        dotted = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(leaf_keys(value, dotted))
        else:
            result.add(dotted)
    return result


def field_key_for_error(path: str) -> str | None:
    key = re.sub(r"\[\d+\]", "", path.removeprefix("settings."))
    return key if key in FIELD_BY_KEY else None


def profile_help_id(profile: Any) -> str:
    return PROFILE_HELP_IDS.get(str(profile), PROFILE_HELP_IDS["core"])


class SettingsFormModel:
    """Preserve raw values while exposing canonical validity and dirty state."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = deepcopy(document)
        self.baseline = deepcopy(document)
        self.errors: dict[str, str] = {}
        self.canonical: dict[str, Any] | None = None
        self.validate()

    @classmethod
    def from_raw(cls, document: dict[str, Any]) -> "SettingsFormModel":
        report = normalize_settings_document(document)
        merged = deepcopy(report["settings"])
        for field in FIELDS:
            try:
                raw_value = get_value(document, field.key)
            except KeyError, TypeError:
                continue
            if field.key == "gui.language" and isinstance(raw_value, str):
                normalized = raw_value.casefold().replace("_", "-")
                if normalized in GUI_LANGUAGES:
                    raw_value = normalized
            if field.kind in {"directory", "file"} and isinstance(raw_value, str):
                if raw_value.casefold().startswith(("%localappdata%", "%programdata%")):
                    raw_value = get_value(merged, field.key)
            if field.kind == "roots" and isinstance(raw_value, list):
                normalized_roots = get_value(merged, field.key)
                if isinstance(normalized_roots, list) and len(normalized_roots) == len(raw_value):
                    raw_value = [
                        normalized_roots[index]
                        if isinstance(item, str)
                        and item.casefold().startswith(("%localappdata%", "%programdata%"))
                        else item
                        for index, item in enumerate(raw_value)
                    ]
            set_value(merged, field.key, deepcopy(raw_value))
        for key, value in document.items():
            if key not in merged and not key.startswith("_comment"):
                merged[key] = deepcopy(value)
        # Top-level unknown keys surface as validation errors; the same rule
        # must hold one level down, or a typo inside a settings group is
        # silently dropped from the document and the canonical result while
        # the equivalent top-level typo is loudly reported. Copy nested
        # unknown keys through so the validator can see and report them.
        for key, value in document.items():
            if isinstance(value, dict) and key in merged and isinstance(merged[key], dict):
                for nested_key, nested_value in value.items():
                    if nested_key not in merged[key] and not nested_key.startswith("_comment"):
                        merged[key][nested_key] = deepcopy(nested_value)
        return cls(merged)

    @property
    def dirty(self) -> bool:
        return self.document != self.baseline

    @property
    def valid(self) -> bool:
        return not self.errors and self.canonical is not None

    @property
    def restart_required(self) -> bool:
        return any(
            field.key not in GUI_IMMEDIATE_FIELDS
            and field.kind != "readonly"
            and get_value(self.document, field.key) != get_value(self.baseline, field.key)
            for field in FIELDS
        )

    @property
    def language(self) -> str:
        value = get_value(self.document, "gui.language")
        normalized = value.casefold().replace("_", "-") if isinstance(value, str) else ""
        return normalized if normalized in GUI_LANGUAGES else "en"

    @property
    def scale(self) -> str:
        value = get_value(self.document, "gui.scale")
        return value if isinstance(value, str) and value in GUI_SCALES else "system"

    def update(self, key: str, value: Any) -> None:
        if key not in FIELD_BY_KEY:
            raise KeyError(key)
        if FIELD_BY_KEY[key].kind == "readonly":
            raise ValueError("read-only settings cannot be changed")
        set_value(self.document, key, value)
        self.validate()

    def validate(self) -> None:
        report = normalize_settings_document(self.document)
        self.errors = {}
        for item in report["errors"]:
            key = field_key_for_error(item["path"]) or item["path"].removeprefix("settings.")
            self.errors[key] = _field_error_message(key)
        expected = set(FIELD_BY_KEY)
        observed = leaf_keys(self.document)
        missing = expected - observed
        unknown = observed - expected
        for key in sorted(missing):
            self.errors[key] = "Required setting is missing."
        for key in sorted(unknown):
            self.errors[key] = "Unknown setting is not supported."
        self.canonical = report["settings"] if not self.errors else None

    def mark_saved(self) -> None:
        if self.canonical is None:
            raise ValueError("invalid settings cannot become the baseline")
        self.document = deepcopy(self.canonical)
        self.baseline = deepcopy(self.canonical)
        self.validate()

    def adopt_saved(self, document: Mapping[str, Any]) -> None:
        """Adopt a document another save path just published as the baseline."""
        self.document = deepcopy(dict(document))
        self.validate()
        self.mark_saved()


__all__ = [
    "FIELDS",
    "FIELD_BY_KEY",
    "GUI_SCALE_HELP_ID",
    "GUI_IMMEDIATE_FIELDS",
    "PROFILE_HELP_IDS",
    "TAB_IDS",
    "FieldDescriptor",
    "SettingsFormModel",
    "field_key_for_error",
    "get_value",
    "leaf_keys",
    "profile_help_id",
    "set_value",
]
