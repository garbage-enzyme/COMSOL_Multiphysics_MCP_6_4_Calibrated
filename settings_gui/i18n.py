"""Isolated gettext loading with runtime language switching."""

from __future__ import annotations

import gettext
import struct
import sys
from pathlib import Path

from comsol_mcp.settings import GUI_LANGUAGES, GUI_SCALES

from .constants import DOMAIN
from .model import GUI_SCALE_HELP_ID, PROFILE_HELP_IDS

LOCALE_ROOT = Path(__file__).resolve().parent / "locales"
LANGUAGE_LOCALES = {"en": "en", "zh-cn": "zh_CN", "zh-tw": "zh_TW"}
LANGUAGE_SELF_NAMES = {"en": "English", "zh-cn": "简体中文", "zh-tw": "繁體中文"}

# This inventory is the contract shared by the checked-in PO/MO catalogs and
# the runtime call sites. Setting keys and serialized enum values are excluded
# intentionally because they must remain literal in every language.
MESSAGE_IDS = (
    "COMSOL MCP Settings",
    "Interface and Language",
    "Feature Settings",
    "Independent Feature Extensions",
    "Read/Write Directories",
    "MCP Connection",
    "Verification and Safety",
    "Manual Auto-Retrieval",
    "Solver Ownership",
    "About",
    "Transport mode",
    "Python direct (default, fully compatible)",
    "Rust shim (lower memory, experimental)",
    "Standalone program (required for Rust shim mode)",
    "Standalone program path",
    "Settings schema identity.",
    "Settings schema version.",
    "SHA-256",
    "Check program",
    "Enter the standalone program path first.",
    "File not found.",
    "SHA-256 mismatch. Check the published hash.",
    "Switch transport",
    "The standalone program path must be absolute.",
    "The file cannot be read.",
    "Enter the published SHA-256 first.",
    "The program did not run to report its version.",
    "Unrecognized program: it is not a shim binary.",
    "Version mismatch: this program is {found}, the package expects {expected}.",
    "Platform mismatch: this program targets {found}; this computer needs {expected}.",
    "Verified. SHA-256, version and platform match. Version: {version} ({platform})",
    "Current state",
    "Configured mode: {mode}",
    "Verified active host: {mode} (a restart is required for the configured mode)",
    "Verified active host: none",
    "Active host: UNKNOWN ({parts})",
    "Verified active hosts: {parts}",
    "Before switching, close every agent session that uses this server "
    "(including the one that opened this window). The button refuses while "
    "any server process is running or any state is UNKNOWN.",
    "Save or discard the other changes before switching transport.",
    "Refused: the standalone program must pass verification before switching to Rust shim mode.",
    "Refused: server processes are still running ({found}). Close them and try again.",
    "Refused: the running state is UNKNOWN ({found}). Resolve it (or grant access) and try again.",
    "Refused: the change is not valid ({detail}).",
    "Saved: configured mode is now {mode}. It becomes active only after an "
    "agent client starts it; this window does not claim it is active.",
    "Confirm transport switch",
    "Choose how agent clients connect to the COMSOL MCP server. "
    "Switching requires a dedicated confirmation and only takes "
    "effect after every agent session closes and restarts.",
    "COMSOL/Java",
    "Changes take effect only after restarting Codex or the owning MCP client.",
    "Save and Exit",
    "Apply",
    "Cancel",
    "Browse",
    "Clear",
    "Auto-detect",
    "Add folder",
    "Remove",
    "Choose folder",
    "Choose file",
    "Choose index file",
    "GUI release",
    "Installed package version",
    "Desktop shortcut",
    "Create desktop shortcut",
    "Remove desktop shortcut",
    "Replace existing desktop shortcut?",
    "A different shortcut already uses this name. Replace it?",
    "Desktop shortcut ready",
    "The desktop shortcut now opens this exact settings file.",
    "Desktop shortcut could not be created",
    "The existing Desktop item was preserved.",
    "Desktop shortcut removed",
    "The owned desktop shortcut was removed.",
    "No owned desktop shortcut was found.",
    "Desktop shortcut not removed",
    "The Desktop item is not owned by this application and was preserved.",
    "Repositories and acknowledgements",
    "This repository",
    "Thanks: upstream project",
    "Thanks: Ching-Chiang project",
    "MIT License",
    "English",
    "简体中文",
    "繁體中文",
    "Settings schema",
    "Settings schema version",
    "Language",
    "Display Size",
    "Tool Profile",
    "Collaborative Editing",
    "Progressive Tool Catalog",
    "Model Manager",
    "Model Manager Upload",
    "Working Files Folder",
    "Resumable Jobs Folder",
    "Model Read Folders",
    "Results Output Folder",
    "COMSOL Installation Folder",
    "Java Runtime Folder",
    "JDK Folder",
    "Outcome Contract Validation",
    "Artifact Chain Verification",
    "Summary Claim Verification",
    "Producer Driver Compatibility",
    "Keyword Manual Search",
    "Manuals Folder",
    "Search Index File",
    "Semantic Manual Search",
    "Semantic Index Folder",
    "Semantic Model Folder",
    "Solver Owner Name",
    "Language used by this Settings window.",
    GUI_SCALE_HELP_ID,
    "Follow system display settings",
    (
        "Experimental Linux: offline tools only. COMSOL execution is disabled. "
        "Semantic search is not accepted."
    ),
    *PROFILE_HELP_IDS.values(),
    (
        "Folder for working files and locks. Use an ASCII-only path. "
        "\nExample: %PROGRAMDATA%\\comsol_mcp\\runtime"
    ),
    (
        "Optional separate folder for resumable jobs. Leave it empty to use the runtime folder. "
        "\nExample: %PROGRAMDATA%\\comsol_mcp\\runtime\\jobs"
    ),
    (
        "Folders where COMSOL MCP may read your .mph files. Chinese paths are supported. "
        "\nExample: %LOCALAPPDATA%\\comsol_mcp\\models"
    ),
    (
        "Folder where COMSOL MCP writes results and evidence. Use an ASCII-only path. "
        "\nExample: %PROGRAMDATA%\\comsol_mcp\\artifacts"
    ),
    ("Folder where COMSOL Multiphysics 6.4 is installed. \nExample: C:\\COMSOL64\\Multiphysics"),
    (
        "Java folder used by COMSOL. Auto-detect can fill this value. "
        "\nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre"
    ),
    (
        "JDK folder used by COMSOL. Auto-detect can fill this value. "
        "\nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre"
    ),
    (
        "Enable optional interactive collaboration with a COMSOL Desktop connected to a "
        "local Server. This feature composes with every tool profile."
    ),
    (
        "Experimental progressive tool-schema delivery. It is off by default and only "
        "changes discovery pagination; it does not enable tools or change permissions."
    ),
    (
        "Enable the COMSOL Model Manager tools for the selected profile. This is a "
        "separate optional feature and stays off unless you enable it here."
    ),
    (
        "Allow saving a derived copy back to the COMSOL Model Manager. This is separate "
        "from shared Desktop collaboration. Opening, running, and downloading models "
        "work without it."
    ),
    "Check that execution results and scientific conclusions are reported separately.",
    "Check saved result files and their hashes.",
    "Check that summary statements match the saved result values.",
    "Check that a resumed job uses the same producer and driver.",
    "Manual sources and lexical search",
    "Optional semantic search",
    (
        "Enable local keyword search for installed or copied PDF manuals. "
        "This is off by default because COMSOL manuals may not be installed."
    ),
    (
        "Folder scanned recursively when generating the manual index. "
        "Choose the folder containing the PDF manuals."
    ),
    (
        "SQLite FTS5/BM25 index used by manual_search. Enter an ASCII-only SQLite "
        "file or destination folder. A folder uses lexical_manuals.sqlite3."
    ),
    (
        "Enable optional semantic manual-search tools for the selected profile. "
        "This feature requires prepared local indexes and a search model."
    ),
    (
        "Optional folder containing the prepared semantic vector index. "
        "It is independent from the SQLite lexical index."
    ),
    (
        "Optional folder containing the local semantic-search model. "
        "\nExample: %LOCALAPPDATA%\\comsol_mcp\\semantic\\models"
    ),
    "Optional name that identifies who owns the COMSOL session.",
    (
        "One transport value. 'python' keeps the direct Python entry "
        "point. 'shim' opts into the Rust launcher."
    ),
    "Absolute path to the shim binary. Required when transport is 'shim'.",
    "Expected SHA-256 of the shim binary. Required when transport is 'shim'.",
    "Version the verified shim binary reports. Set by the switch confirmation.",
    "Target triple the verified shim binary reports. Set by the switch confirmation.",
    "Python interpreter that runs the server. The standalone launcher starts the server with it.",
    "Where the trusted SHA-256 came from: a project release or a manual import.",
    "Repository that published the release.",
    "Release tag that published the asset.",
    "Name of the release asset the SHA-256 belongs to.",
    "Digest the source published. It equals the expected SHA-256.",
    "When the source was last verified.",
    "Enter a valid absolute path or clear this setting.",
    "Enter an ASCII-only full path, or leave this setting empty.",
    "Enter a valid absolute path.",
    "Enter a valid value for this setting.",
    "Required setting is missing.",
    "Unknown setting is not supported.",
    "Disable evidence check?",
    "Disabling an evidence check makes future results not fully verified. Continue?",
    "Restart required",
    "Invalid settings",
    "Correct every highlighted field before saving.",
    "Save failed",
    "Settings were not saved. Close conflicting editors and try again.",
    "Discard changes?",
    "Close without saving the current edits?",
    "The configured COMSOL root is not a supported 6.4 installation.",
    "Multiple COMSOL 6.4 installations were found. Choose one manually.",
    "No supported COMSOL 6.4 installation was found.",
    "Replace existing values?",
    "Auto-detect would replace these settings: {keys}",
    "Settings conflict",
    "The settings file changed outside this editor. Close this window and reopen settings.",
    "The selected language catalog is unavailable; English is active.",
    (
        "No writable settings file exists. Rebuild canonical settings now?\n\n"
        "Choose No to exit without writing."
    ),
    "Another settings editor is active. Close it and reopen settings.",
    "Settings could not be prepared safely.",
    "Settings are missing or damaged. Preserve them and rebuild defaults?",
    "Generate Index",
    "Generate manual index",
    "Starting index worker...",
    "Cancelling safely...",
    "{percent}% — {files}/{total_files} PDF(s), {pages}/{total_pages} page(s){source}",
    "Replace existing index?",
    "A validated new index will atomically replace the existing file. Continue?",
    "Choose both the PDF folder and SQLite index file first.",
    "Index generation could not start. Check the selected paths and permissions.",
    "Manual index ready",
    "Indexed {pdfs} PDF(s) and {pages} page(s). Corpus fingerprint: {fingerprint}",
    "Index generation failed",
    "The index worker stopped without a completion receipt.",
    "Index generation cancelled",
    "Temporary files were removed and the previous index was preserved.",
    "Manual search is not ready",
    "Choose or generate a valid SQLite manual index before enabling search.",
    "Semantic search is not ready",
    "Enable manual search and choose valid lexical, semantic-index, and model assets first.",
    "Python interpreter",
    "Use the interpreter of this window",
    "Get from GitHub release",
    "Download",
    "SHA-256 source: GitHub release {tag} ({asset}), verified {time}.",
    "SHA-256 source: entered by hand ({time}).",
    "SHA-256 source: not recorded.",
    "Verified against GitHub release {tag}: this file is {asset}.",
    " (from the offline copy)",
    "{file} is not the released {asset} of {tag}. Its SHA-256 is {sha256}.",
    "No launcher file at {path}. The release {tag} provides {asset}.",
    "(empty)",
    "Nothing can be verified: {detail}",
    "The GitHub release could not be read: {detail}",
    "Looking up the GitHub release...",
    "Downloading {asset} from GitHub release {tag}...",
    "Generate now",
    "Discovery manifest: not needed for transport python.",
    "Discovery manifest: ready.",
    "Discovery manifest: out of date. It is generated again at the next start.",
    "Discovery manifest: none yet. It is generated at the next start.",
    "Discovery manifest: no interpreter is set, so it cannot be generated.",
    "Discovery manifest: the last generation failed: {detail}",
    "Discovery manifest: the state is unknown: {detail}",
    "Generating the discovery manifest...",
    "The discovery manifest was not generated: {detail}",
    "Client configurations",
    (
        "Each agent client names the server in its own configuration file. With the "
        "standalone launcher as the entry point, a transport switch in this window "
        "changes no client file."
    ),
    "Update client configurations…",
    "Update client configurations",
    ("Select and verify the standalone program first. The client configurations start it."),
    "No configuration file",
    "The file cannot be read",
    "Not configured for COMSOL MCP",
    "Already up to date",
    "Needs the update",
    "The entry has a shape this window does not edit",
    (
        "Each agent client names the server in its own configuration file. The change "
        "below brings the COMSOL MCP entry to the one entry point. Each edit keeps a "
        "backup copy beside the file."
    ),
    "Scan again",
    "Apply with backup",
    "Restore last backup",
    "Close",
    "The client configurations cannot be read: {detail}",
    "{count} configuration file(s) need the update.",
    "Nothing needs an update.",
    (
        "Update {count} configuration file(s): {clients}? A backup copy is written "
        "beside each file before the edit."
    ),
    "Nothing was changed.",
    "Updated: {clients}. Each file has a backup copy beside it.",
    "No backup to restore.",
    "Restored the backup of: {clients}.",
    "Nothing was restored.",
    "Check and recover…",
    ("That host answered discovery only, so the next start recovers the record on its own."),
    "That host started a worker.",
    "That host was the server.",
    "That host may have started a server.",
    "A previous {mode} host (PID {pid}) left its record. {detail}",
    "Check and recover",
    "answered discovery only; no worker was started",
    "started a worker",
    "was the server",
    "No record is kept.",
    "The previous host is running or cannot be verified. Close its client normally.",
    "That host {phase}.",
    "What the machine found",
    ("Nothing of the previous host remains. The next start recovers the record on its own."),
    "The record could not be proven clean: {reason}",
    "Recovery is refused: {reason}",
    "Processes still attributable to the previous host:",
    "Stop these first. Nothing is stopped for you.",
    (
        "The machine could not read the containment of the previous host. Your "
        "confirmation covers only that."
    ),
    "{count} process(es) are still attributed to the previous host.",
    "The record can be recovered now.",
    "The next start recovers the record on its own.",
    "Recover now",
    (
        "Confirm that nothing from the previous host (PID {pid}) is still running. Its "
        "record is archived, then removed. Nothing is stopped."
    ),
    "Recovered. The record is archived as {name}.",
    "The record was not recovered: {reason}",
    "That host answered discovery only.",
    (
        "That host started a worker, which ended with it, so the next start recovers "
        "the record on its own."
    ),
)

_LAUNCHER_MESSAGES = {
    message: message.replace("desktop shortcut", "application launcher").replace(
        "Desktop shortcut", "Application launcher"
    )
    for message in MESSAGE_IDS
    if "desktop shortcut" in message or "Desktop shortcut" in message
}
MESSAGE_IDS = (*MESSAGE_IDS, *_LAUNCHER_MESSAGES.values())


class Translator:
    def __init__(self, language: str) -> None:
        normalized = language.casefold().replace("_", "-")
        self.language = normalized if normalized in GUI_LANGUAGES else "en"
        self.warning: str | None = None
        try:
            self._catalog = gettext.translation(
                DOMAIN,
                localedir=LOCALE_ROOT,
                languages=[LANGUAGE_LOCALES[self.language]],
                fallback=False,
            )
        except FileNotFoundError, OSError, struct.error:
            self._catalog = gettext.NullTranslations()
            if self.language != "en":
                self.warning = "The selected language catalog is unavailable; English is active."

    def get(self, message: str) -> str:
        if sys.platform == "linux":
            message = _LAUNCHER_MESSAGES.get(message, message)
        return self._catalog.gettext(message)

    __call__ = get


def language_option_labels(translator: Translator) -> dict[str, str]:
    return {key: f"{translator(LANGUAGE_SELF_NAMES[key])} ({key})" for key in GUI_LANGUAGES}


def scale_option_labels(translator: Translator) -> dict[str, str]:
    return {
        key: (
            f"{translator('Follow system display settings')} (system)"
            if key == "system"
            else f"{key}%"
        )
        for key in GUI_SCALES
    }


__all__ = [
    "LANGUAGE_LOCALES",
    "LANGUAGE_SELF_NAMES",
    "LOCALE_ROOT",
    "MESSAGE_IDS",
    "Translator",
    "language_option_labels",
    "scale_option_labels",
]
