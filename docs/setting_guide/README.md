# COMSOL MCP Settings Guide

Applies to COMSOL MCP `0.7.8` and settings schema `1.3.0`.

The Settings GUI is the primary way to configure COMSOL MCP. Direct JSON editing
remains supported for developers, agents, automation, recovery, and advanced
deployments. Ordinary users should not need to edit JSON by hand. Both methods
write the same shared `settings.json`. There is no per-agent configuration file.

Saved changes take effect only after restarting Codex or the MCP client that owns
the server process.

## Open the Settings GUI

From any MCP profile, call:

```text
settings.start
```

The installed command-line fallback is:

```powershell
comsol-mcp-settings
comsol-mcp-settings --settings-path "D:\settings\settings.json"
comsol-mcp-settings --settings-path "D:\settings\settings.json" --validate-only
```

This executable starts the GUI directly. It does not require or start an MCP
stdio host, COMSOL, or Java. Use `--settings-path` to bind it to the exact file
used by the MCP client. `--validate-only` verifies the package, settings target,
GUI runtime, and shortcut prerequisites without importing Tk or writing a file.

The About page provides explicit **Create desktop shortcut** and **Remove desktop
shortcut** actions. The equivalent commands are:

```powershell
comsol-mcp-settings --settings-path "D:\settings\settings.json" --create-desktop-shortcut
comsol-mcp-settings --settings-path "D:\settings\settings.json" --shortcut-status
comsol-mcp-settings --settings-path "D:\settings\settings.json" --remove-desktop-shortcut
```

The per-user link is named `COMSOL MCP Settings.lnk` and remains bound to that
exact settings file. Installation, deployment, MCP startup, `settings.start`,
first launch, Save, and Apply never create it. A stale or foreign same-name item
is preserved until the user confirms replacement in the GUI or repeats the
create command with `--replace-existing-shortcut`. Remove deletes only an owned
shortcut. It preserves foreign or damaged Desktop items.

From a repository checkout or unpacked source distribution, use the root manual
launcher:

```powershell
.\Open_Settings_GUI.ps1
.\Open_Settings_GUI.ps1 -PythonPath "D:\path\to\python.exe"
.\Open_Settings_GUI.ps1 -PythonPath "D:\path\to\python.exe" -SettingsPath "D:\settings\settings.json"
.\Open_Settings_GUI.ps1 -ValidateOnly
```

Without `-PythonPath`, the script checks the active virtual environment, the
environment containing `comsol-mcp-settings`, `python.exe` on `PATH`, and the
Windows Python launcher for CPython 3.14. An explicit `-SettingsPath` must be
absolute and its parent directory must already exist. `-ValidateOnly` verifies
the interpreter, package import, and optional settings locator, prints a
path-free JSON receipt, and does not create the settings file, open Tk, or start
COMSOL.

Opening Settings does not start COMSOL or begin a calculation. After an agent opens
the window, it must pause and let the user finish instead of editing the JSON in
the background.

The first time an installed copy is used, the window asks whether it may create the
settings. Nothing is written until the user confirms. Confirmation creates:

```text
%LOCALAPPDATA%\comsol_mcp\settings.json
%LOCALAPPDATA%\comsol_mcp\models

%PROGRAMDATA%\comsol_mcp\runtime
%PROGRAMDATA%\comsol_mcp\artifacts
```

The first two locations work when the Windows user name contains Chinese or other
non-ASCII characters. The last two store working records, locks, and formal
outputs. They must contain only ASCII characters, so they are placed under the
normally ASCII `%PROGRAMDATA%` folder. Folders for optional features are not
created.

If no COMSOL path has been saved, the window opens the `COMSOL/Java` page and looks
for COMSOL 6.4 and its included Java:

- If exactly one usable installation is found, its paths appear in the boxes but
  are not saved automatically.
- If none is found, the boxes stay empty. The window does not invent a path or stop
  the user with an error.
- If several installations are found, the user chooses one. The window does not
  guess.
- After installing or moving COMSOL, click `Auto-detect` to look again.
- Click `Browse` to choose a folder manually.

## Use the GUI

Every option shows the exact name used in JSON. Path options include examples and
can also be selected with `Browse`.

- `Apply` checks and saves the settings, then keeps the window open.
- `Save and Exit` checks and saves the settings, then closes the window.
- `Cancel` closes the window without saving the current changes.
- A value that cannot be used is shown in red, and saving stays disabled until it
  is corrected.
- After the user changes a setting, the window explains that Codex or the MCP
  client must be restarted.
- Paths found automatically show the lasting restart message without displaying a
  restart pop-up as soon as the window opens.
- Changing the interface language keeps unsaved values and the current page.
- Changing interface size previews the selected scale immediately. Choose
  `Follow Windows display settings` unless a fixed 100%, 125%, 150%, or 200% size
  is more comfortable.
- The explanation below `profile.name` changes with the selected profile and says
  what it is for and when it should be avoided.

### The MCP Connection tab

The `MCP Connection` tab sets how agent clients reach the server.

1. `Transport mode` selects `Python direct` or `Rust shim`. `Confirm transport
   switch` saves the selection after the checks in the tab pass.
2. `Python interpreter` names the interpreter that runs the server. `Use the
   interpreter of this window` enters the interpreter that runs Settings.
3. `Standalone program path` and `SHA-256` name the launcher and its published
   digest. `Get from GitHub release` reads the release of the installed version
   and compares the file with the released asset. `Download` copies the released
   launcher into `launcher` inside the working files folder. It is available only
   when no matching file is there. `Check program` hashes the file and reads its
   version.
4. The line below the buttons names the source of the SHA-256: a GitHub release,
   or an entry by hand.
5. `Current state` shows the saved mode, the verified running host, and the
   discovery manifest that the launcher uses. `Generate now` generates the
   manifest ahead of the next start.
6. `Update client configurations…` opens a window over the configuration files
   of Codex CLI, Claude Code, Zcode CLI, and the DSH web profile. The window shows
   the change that brings each COMSOL MCP entry to the one entry point. `Apply
   with backup` asks once and writes a backup copy beside each file before the
   edit. `Restore last backup` restores the newest backup while the file is still
   as written.

Three operation examples:

1. **First selection**. Set `Transport mode` to `Rust shim`. Click `Use the
   interpreter of this window` to enter the `Python interpreter`. Enter the
   launcher path under `Standalone program path`, then click `Get from GitHub
   release`. When the file is the released asset, `SHA-256` receives the
   released digest. When no matching file is there, `Download` becomes
   available: it copies the released launcher into `launcher` inside the
   working files folder, enters the path and the SHA-256, and the program
   passes the check. The line below the buttons names the source of the
   SHA-256: a GitHub release, or an entry by hand. After every check in the tab
   passes, click `Confirm transport switch`. Then open
   `Update client configurations…`, read the change for each file, and click
   `Apply with backup`. This is done once, and the client configurations need
   no further edit. Open the client: it receives the complete tool list of the
   selected profile.
2. **Close with ×, then reopen**. After the tool list has loaded, or after the
   first call has returned, close the client with × and open it again at once.
   The new connection reuses the same runtime directory, loads the tool list,
   and the call succeeds. Between the close and the reopen, `Current state` on
   the `MCP Connection` tab says what the previous host did: when the client
   had loaded the tool list only, it says that the host answered discovery
   only, so the next start recovers the record on its own; when a tool had
   been called, it says that the host started a worker, which ended with it, so
   the next start recovers the record on its own. `Check and recover…` shows
   the record of the same host and, under what the machine found, that nothing
   of the previous host remains and the next start recovers the record on its
   own. The next start recovers the record by itself and records the recovery
   in the new record.
3. **Retry after occupation**. While another client uses the same runtime
   directory, a newly started launcher refuses to start. The diagnostic begins
   with `[admission_domain_busy]`, names the host that is still active, and asks
   to close its client normally and retry. Close the occupying client normally,
   or reconnect with the reconnect function of the client; the call then
   succeeds. When a record remains after an abnormal exit, `Check and recover…`
   shows the previous host, what it started, what the machine verified, and any
   process still attributed to it. Stop those yourself first, then click
   `Recover now`. It asks once, archives the record, then removes it.

Only one Settings window can edit a file at a time. If the user opens it again, the
second window explains that Settings is already open. If another program changes
the same file while the window is open, saving stops so that neither copy silently
overwrites the other.

Language choices are displayed by self-name and stored key:

```text
English (en)
简体中文 (zh-cn)
繁體中文 (zh-tw)
```

Legacy `zh_CN` and `zh_TW` values are read and normalized to `zh-cn` and `zh-tw`.

## Where Settings Are Read

The read and write target is resolved in this order:

1. The absolute file selected by `COMSOL_MCP_SETTINGS_PATH`.
2. The project-root `settings.json` in a source checkout.
3. `%LOCALAPPDATA%\comsol_mcp\settings.json` in an installed deployment.
4. The packaged read-only template, used only to offer first-run setup.

The GUI never writes into `site-packages`. A settings path may contain Unicode,
but it must be an ordinary file whose path contains no symbolic link or junction.

The document must be UTF-8 JSON, contain exactly one object, contain no duplicate
keys, and be no larger than 64 KiB. Unknown fields and invalid values are reported
through `capabilities.project_settings.settings_errors` without exposing local
paths. A missing field uses its safe default. An invalid leaf falls back only that
leaf. Malformed JSON falls back to the complete default document.

## Path Rules

The portable prefixes `%LOCALAPPDATA%` and `%PROGRAMDATA%` are expanded when a
settings document is loaded. Other environment-variable tokens are not expanded.
All configured paths must be absolute. Empty strings, relative paths, and control
characters are invalid.

| Path type | Unicode support | Default |
| --- | --- | --- |
| Settings file | Yes | `%LOCALAPPDATA%\comsol_mcp\settings.json` |
| Model-read roots | Yes | `%LOCALAPPDATA%\comsol_mcp\models` |
| Runtime and solver lease | ASCII only | `%PROGRAMDATA%\comsol_mcp\runtime` |
| Durable jobs override | ASCII only | `null`, derived below runtime |
| Owned artifacts | ASCII only | `%PROGRAMDATA%\comsol_mcp\artifacts` |
| COMSOL and Java | Installation-dependent | `null`, discovered by the GUI |
| Semantic assets | Backend-dependent. Use ASCII when possible | `null` |

Model-read roots may contain Chinese or other Unicode characters. Runtime,
durable-job, and artifact roots containing non-ASCII characters are rejected by
the GUI before save and by backend validation when JSON is edited directly.

## Settings Reference

### Document and Interface

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `schema_name` | `"comsol_mcp.settings"` | Read-only schema identity. Must match exactly. |
| `schema_version` | `"1.5.0"` | New writes use `1.5.0`. `1.0.0`, `1.1.0`, `1.2.0`, `1.3.0`, and `1.4.0` are read and migrated in memory. |
| `transport` | `"python"` | `"python"` or `"shim"`. One value, never two enabled booleans. `"shim"` requires `shim_binary.path`, `shim_binary.sha256`, `shim_binary.version` and `shim_binary.platform` to identify the exact binary. |
| `shim_binary.path` | `null` | Absolute path to the shim binary. Required when `transport` is `"shim"`. |
| `shim_binary.sha256` | `null` | Expected SHA-256 of the shim binary. Required when `transport` is `"shim"`. |
| `shim_binary.version` | `null` | Version the shim binary reports for `--version`. Required when `transport` is `"shim"`; the switch confirmation fills it after verification. |
| `shim_binary.platform` | `null` | Target triple the shim binary reports for `--version`, for example `x86_64-pc-windows-msvc`. Required when `transport` is `"shim"`. |
| `shim_binary.source.kind` | `null` | Where `shim_binary.sha256` came from: `"github_release"` for a project release or `"manual"` for a SHA-256 the user entered. `null` records no source. The switch confirmation writes `"manual"`. |
| `shim_binary.source.repository` | `null` | Repository that published the release. Required when `shim_binary.source.kind` is `"github_release"`. |
| `shim_binary.source.tag` | `null` | Release tag that published the asset. Required when `shim_binary.source.kind` is `"github_release"`. |
| `shim_binary.source.asset` | `null` | Name of the release asset the SHA-256 belongs to. Required when `shim_binary.source.kind` is `"github_release"`. |
| `shim_binary.source.digest` | `null` | Digest the source published. It equals `shim_binary.sha256`. The loader clears a different value and reports it in `settings_errors`. |
| `shim_binary.source.verified_at` | `null` | UTC time of the last verification in ISO 8601 format, for example `2026-11-16T09:41:07+00:00`. |
| `python.executable` | `null` | Absolute path of the Python interpreter that runs the server. The standalone launcher starts it for `transport` `"python"` and uses it as the worker when `COMSOL_MCP_SHIM_CHILD` is not set. Use one literal path without environment references or `~`. Leave it empty only when the client itself launches `python -m comsol_mcp.server`. |
| `gui.language` | `"zh-cn"` | `"en"`, `"zh-cn"`, or `"zh-tw"`. |
| `gui.scale` | `"system"` | `"system"`, `"100"`, `"125"`, `"150"`, or `"200"`. The GUI displays the numeric choices as percentages. |

One host serves one runtime directory. When the previous host is gone but
left a record it cannot prove clean — a record without a containment
identity, or a Windows record whose Job name no longer opens after the
host exited — a new host refuses to start with
`admission_state_uncertain`, keeps the record and stops nothing. Two
records of the standalone launcher need no operator: a session that answered
discovery only records that it started no worker, and a session that started
a worker records that. The worker tree of the launcher lived in a job that
ended with the launcher. When the launcher is gone, every process the record
names is gone, and no child of the host remains, the next start recovers the
record on its own and records the recovery. Any other record keeps the
operator flow. The
diagnostic names the operator flow: `python -m comsol_mcp.host_admission
--show <runtime-dir>` prints the record's identity and the exact `--recover`
command. Run it only after confirming independently that nothing from the
previous host is still running. `--show` also says whether `--recover` would
proceed now and lists any process still attributable to the previous host,
such as a child it started or the console host of a console it opened that
is still in use; stop those yourself first, because nothing is
stopped for you. The `MCP Connection` tab offers the same flow without the
command line: `Check and recover…` shows the previous host, what it started,
what the machine verified, and any process still attributed to it. `Recover
now` archives the record, then removes it, after one confirmation.
`--recover` archives the record before removing it, refuses
while anything from the previous host is still visible, and writes a receipt
that keeps what the machine verified apart from what your confirmation covers.

### Tool Profile

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `profile.name` | `"core"` | `core`, `basic_fem`, `wave_optics`, `electro_chemistry`, `experimental`, `full`, or `comsolless_read_only`. The stored value is lower-case. Unsupported values fall back to `core` with reported provenance. |

New users can begin with the smaller `core` surface when safety is the priority.
Most users doing ordinary simulation should choose `basic_fem`. Profiles only
control COMSOL automation/simulation and future autonomous-exploration tool
visibility. Manual lookup, semantic retrieval, and shared collaboration use
independent Boolean feature gates and may be enabled together for any profile.

| Profile | Best suited to |
| --- | --- |
| `core` | Safety-first default for new users: fewer operations, model inspection, jobs, and careful single-point checks. |
| `basic_fem` | Recommended for most users: ordinary FEM construction, result export, and Windows standalone packages. |
| `wave_optics` | Optical and metasurface work, field review, Wave Optics checks, point audits, and staged parameters. |
| `experimental` | Extra helpers that are broader or less mature and require careful review. |
| `full` | Legacy migration that needs nearly every non-feature tool and accepts weaker file containment. Not recommended for new users. |
| `comsolless_read_only` | Computers without a COMSOL installation: offline model/evidence inspection tools only. Nothing can start COMSOL or Java. |
| `electro_chemistry` | Isolated Electrochemistry Module profile: Core plus electrochemistry discovery, interface creation, electrode reaction, and electrolyte tools. Not merged into default or `full`. |

### Runtime and Containment

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `runtime.directory` | `%PROGRAMDATA%\comsol_mcp\runtime` | Server-owned runtime and lease root. Use `null` only to delegate to the legacy platform fallback. A configured value must be absolute and ASCII-only. |
| `runtime.jobs_directory` | `null` | Optional durable-job override. `null` derives the job directory from the effective runtime root. A configured value must be absolute and ASCII-only. |
| `paths.model_read_roots` | `[%LOCALAPPDATA%\comsol_mcp\models]` | Approved immutable source-model roots. Values must be unique absolute paths. Unicode is supported. `[]` deliberately rejects every model input. |
| `paths.artifact_write_root` | `%PROGRAMDATA%\comsol_mcp\artifacts` | MCP-owned artifacts, manifests, and evidence. Use `null` only to derive the legacy owned-artifact root. A configured value must be absolute and ASCII-only. |

A path accepted by settings validation is not automatically authorized for every
operation. Tools still enforce existence, containment, extension, link/junction,
overwrite, and operation-specific rules.

### COMSOL and Java

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `comsol.installation_root` | `null` | COMSOL Multiphysics 6.4 installation root. The GUI can discover it without starting COMSOL. An explicit standalone tool argument has precedence. |
| `java.java_home` | `null` | Optional Java runtime home. Auto-detection prefers the COMSOL-bundled runtime. |
| `java.jdk_home` | `null` | Optional JDK home. It commonly matches `java.java_home` for the validated COMSOL runtime. |

Java lookup order is the usable COMSOL-bundled runtime, `JAVA_HOME`, `JDK_HOME`,
then `PATH`. Auto-detect never replaces a non-null value without confirmation.

### Shared Server and Ownership

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `shared_server.enabled` | `false` | Independent Boolean gate for the explicit local Desktop/attached-Server workflow. It composes with every profile and never starts or terminates the user's COMSOL Server. |
| `model_manager.enabled` | `false` | Independent Boolean gate for the optional COMSOL Model Manager tools. It composes with every profile and is separate from `shared_server.enabled` in both directions, so sharing a session never grants Model Manager access. While it is off the tools are not registered at all. |
| `model_manager.upload_enabled` | `false` | Independent Boolean gate for saving back to the Model Manager. It is separate from `model_manager.enabled` in both directions, so enabling the feature does not grant write access. Opening, running, and downloading keep working while it is off. When it is on, an upload still requires an explicit derived source identity and is refused on any existing destination, revision mismatch, or overwrite. |
| `discovery.pagination_enabled` | `false` | Enables the experimental `tools/list` cursor adapter independently of the profile. It changes delivery only, not permitted tools or side effects. When disabled, `tools/list` returns the complete ordinary list. When enabled, it returns bounded pages with the total in `_meta`. Clients must read that metadata and fetch subsequent pages for the complete list. |
| `ownership.owner` | `null` | Optional non-empty owner label, at most 256 characters and without control characters. `null` derives a bounded label from the parent process. |

### Evidence Integrity

| Key | Default | Meaning |
| --- | --- | --- |
| `evidence_integrity.checks.outcome_contract_validation` | `true` | Validates declared execution and outcome contracts. |
| `evidence_integrity.checks.artifact_chain_verification` | `true` | Verifies artifact bytes, provenance, and hash chains. |
| `evidence_integrity.checks.summary_claim_verification` | `true` | Checks summary claims against cited artifact values. |
| `evidence_integrity.checks.producer_driver_compatibility` | `true` | Verifies producer and driver identity before resume. |

Disabling any check is an exploration opt-out. Affected formal results remain
explicitly unverified.

### Manual Keyword Search

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `manuals.root` | `null` | Original COMSOL manuals/PDF folder recursively scanned by **Generate Index**. |
| `lexical_docs.enabled` | `false` | Independent gate for `manual_search` and `manual_read_pages`. |
| `lexical_docs.index_path` | `null` | ASCII-only SQLite file or destination folder. A folder resolves to `lexical_manuals.sqlite3`. |

The Docs tab builds the index in an isolated background process. Its progress
dialog reports the stage, current PDF, processed PDF/page counts, and percentage.
The worker validates SQLite integrity, metadata, and row counts before an atomic
replacement. Cancellation or failure removes the exact temporary file and
preserves the previous valid index. A successful build does not silently enable
manual or semantic search.

### Optional Semantic Retrieval

| Key | Default | Meaning and accepted values |
| --- | --- | --- |
| `semantic_docs.enabled` | `false` | Independent Boolean gate for the isolated semantic tools. It composes with every profile and with `shared_server.enabled`. |
| `semantic_docs.root` | `null` | Optional root for the prepared semantic vector index. It is separate from the SQLite lexical index. |
| `semantic_docs.model_path` | `null` | Optional local semantic-model revision directory. |

Leaving the asset values at `null` is valid. Enabling `semantic_docs.enabled`
becomes useful only after the required preprocessed assets exist.

## Developer and Agent JSON Editing (Advanced)

Use JSON when a developer or agent needs reproducible automation, an installer
manages settings, the GUI cannot be used, or recovery requires it. Agent editing
requires an explicit user request. Stop the MCP host and close the GUI before
editing. Modify only the resolved writable file, validate it, then restart the
exact owning client.

Canonical default template:

```json
{
  "schema_name": "comsol_mcp.settings",
  "schema_version": "1.3.0",
  "profile": {"name": "core"},
  "runtime": {
    "directory": "%PROGRAMDATA%/comsol_mcp/runtime",
    "jobs_directory": null
  },
  "paths": {
    "model_read_roots": ["%LOCALAPPDATA%/comsol_mcp/models"],
    "artifact_write_root": "%PROGRAMDATA%/comsol_mcp/artifacts"
  },
  "shared_server": {"enabled": false},
  "model_manager": {"enabled": false, "upload_enabled": false},
  "discovery": {"pagination_enabled": false},
  "evidence_integrity": {
    "checks": {
      "outcome_contract_validation": true,
      "artifact_chain_verification": true,
      "summary_claim_verification": true,
      "producer_driver_compatibility": true
    }
  },
  "manuals": {"root": null},
  "lexical_docs": {"enabled": false, "index_path": null},
  "semantic_docs": {
    "enabled": false,
    "root": null,
    "model_path": null
  },
  "ownership": {"owner": null},
  "java": {"java_home": null, "jdk_home": null},
  "comsol": {"installation_root": null},
  "gui": {"language": "zh-cn", "scale": "system"}
}
```

Existing `COMSOL_MCP_*`, `COMSOL_SEMANTIC_*`, `JAVA_HOME`, and `JDK_HOME`
variables remain compatibility overrides. A value already present in the process
environment has precedence over the corresponding JSON-derived environment value.
New user deployments should use the GUI. Developer and agent automation may use
the same JSON file, but must not create separate environment-only configurations.

## Update and Recovery

### Offline Inspection and Evidence Tools (alpha7.3)

Five read-only, solver-free tools ship in every profile. They inspect saved
`.mph` archives and offline evidence with COMSOL closed and never import or
start COMSOL, Java, MPh, or JPype:

| Tool | Purpose |
| --- | --- |
| `mph_inspect` | Bounded offline inspection of one `.mph` archive: declared version, node/runnable/solved/preview state, parameters, tags, savepoints, deterministic size breakdown. |
| `mph_diff` | Two-archive metadata/tag/parameter/entry diff with input-immutability proof. A zero diff is not a scientific equivalence proof. |
| `model_identity` | Read-only identity for source/derived files with checkpoint readiness. Live session identity is structured-unavailable unless explicitly requested from an already-connected session. |
| `runtime_compatibility_status` | Active Python/MPh/JPype identities, supported ranges, profile, and skill-layer hashes. Bound COMSOL identity only on explicit request. No fallback runtime is ever selected. |
| `offline_export_validate` | Checks manifest consistency, paths, IDs, byte counts, hashes, and actual CSV columns offline. CSV units remain declared, not verified. |

The `comsolless_read_only` profile exposes exactly these five tools and
nothing else, so lightweight computers without COMSOL can probe models and
offline evidence. The `electro_chemistry` profile keeps its Electrochemistry
Module tools isolated from `core` and `full`. Switching into or out of these
profiles requires an MCP host restart like any other profile change.

These tools produce integrity evidence only. They never replace FEM
validation, solver evidence, or the durable-job receipt chain.

Before updating or reinstalling, back up the effective writable `settings.json`.
If `COMSOL_MCP_SETTINGS_PATH` is set, back up that exact file. After installation,
restore or review the settings, restart the MCP client, and inspect
`capabilities.project_settings` for:

```text
configuration_state: valid
settings_errors: []
setup_required: false
```

If the file is missing, malformed, duplicated-key, non-UTF-8, oversized, or uses
an unsupported future schema, the GUI offers only bounded recovery or exit. A
confirmed recovery preserves one damaged copy and writes canonical `1.3.0`
settings atomically.

For the evidence-check meanings, see
[`../evidence_integrity/README.md`](../evidence_integrity/README.md). For the
default-off shared Desktop/Server workflow, see
[`../interactive_shared_session/README.md`](../interactive_shared_session/README.md).
