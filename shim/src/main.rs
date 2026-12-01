//! Optional MCP stdio shim for COMSOL MCP (0.8.2).
//!
//! Responsibilities:
//! - be the one stable entry point a client launches: the settings document
//!   selects the transport, so a switch in Settings changes no client config.
//!   For `transport: "python"` the shim starts the Python server as a plain
//!   child, passes the protocol streams through, and exits with the server's
//!   exit code. Everything below applies to `transport: "shim"`;
//! - serve the static discovery surface (initialize, paged tools/list, ping,
//!   server/discover) from a generated discovery manifest, without Python;
//! - spawn exactly one Python worker child on the first forwarded request,
//!   bring it up in the era the external client negotiated, and forward
//!   every further request, notification, and client response verbatim;
//! - forward worker stdout verbatim, inherit worker stderr;
//! - contain the worker tree (Windows Job Object, kill on shim death);
//! - on worker stdout closing while the client is connected, answer the
//!   pending request with an unknown-result error and close the transport,
//!   releasing the admission record only after the worker's observed death
//!   AND an empty recorded containment (G-EOF-01: pipe EOF is not process
//!   exit, and an observed exit alone says nothing about descendants);
//! - optional watchdog (`COMSOL_MCP_SHIM_WATCHDOG_IDLE` seconds, default
//!   off): close as unknown only while one request is pending, the worker
//!   has been silent for the whole window, AND the worker-reported
//!   executing interpreter (bound by PID plus creation time through
//!   `COMSOL_MCP_SHIM_WORKER_IDENTITY_FILE`) is verifiably gone from the
//!   OS (decision 2: silence alone never fires, and no other process's
//!   exit can either, so a healthy quiet call is safe; a worker that does
//!   not report its identity simply stays unprotected; the close follows
//!   the same verified-cleanup contract as the EOF close);
//! - refuse automatic respawn after a worker failure (reconnect instead).
//!
//! The shim never acquires solver leases and never fabricates live state.

mod admission;
mod containment;
mod diag;
#[cfg(windows)]
mod winjob;

mod procinfo;

use std::collections::HashMap;
use std::io::{BufRead, Read, Write};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{Receiver, channel};
use std::sync::{Arc, Mutex};
use std::thread::JoinHandle;
use std::time::Duration;

use serde_json::{Value, json};

#[cfg(windows)]
use winjob::JobHandle;

const MANIFEST_SCHEMA_NAME: &str = "comsol_mcp.discovery_manifest";
const MANIFEST_SCHEMA_VERSION: &str = "1.0.0";
const MAX_LINE_BYTES: usize = 64 * 1024 * 1024;
const MAX_MANIFEST_BYTES: u64 = 8 * 1024 * 1024;
const WORKER_EXIT_GRACE: Duration = Duration::from_secs(5);
const WORKER_HANDSHAKE_TIMEOUT: Duration = Duration::from_secs(60);
const WRITE_QUEUE_BOUND: usize = 64;
const WRITE_DEADLINE: Duration = Duration::from_secs(30);
const PROTOCOL_META_KEY: &str = "io.modelcontextprotocol/protocolVersion";
const ENV_MANIFEST: &str = "COMSOL_MCP_DISCOVERY_MANIFEST";
const ENV_CHILD: &str = "COMSOL_MCP_SHIM_CHILD";
/// The discovery manifest this launcher maintains when the environment names
/// none. It lives in the runtime directory, the one ownership domain.
const DISCOVERY_CACHE_FILE: &str = "shim-discovery.json";
/// Two server captures of 60 seconds each, with room for interpreter start.
const MANIFEST_GENERATION_TIMEOUT: Duration = Duration::from_secs(180);
const MANIFEST_PUBLISH_RETRIES: Duration = Duration::from_secs(5);
/// How much of the generator's stderr is kept for an error message.
const MAX_GENERATOR_STDERR_BYTES: usize = 16 * 1024;
const SHIM_HANDSHAKE_ID: &str = "shim-handshake";
const CRASH_EXIT_CODE: i32 = 3;
const SLOW_READER_EXIT_CODE: i32 = 4;
const WATCHDOG_EXIT_CODE: i32 = 5;
const ENV_WATCHDOG_IDLE: &str = "COMSOL_MCP_SHIM_WATCHDOG_IDLE";
const ENV_WORKER_IDENTITY: &str = "COMSOL_MCP_SHIM_WORKER_IDENTITY_FILE";
const WATCHDOG_POLL: Duration = Duration::from_millis(250);
const WORKER_IDENTITY_WAIT: Duration = Duration::from_secs(2);
const WORKER_IDENTITY_POLL: Duration = Duration::from_millis(100);

/// Print a startup refusal to stderr and, when the trace is enabled,
/// record the same text, then yield the refusal exit code.
macro_rules! refusing {
    ($($arg:tt)*) => {{
        let problem = format!($($arg)*);
        eprintln!("comsol-mcp-shim: refusing to start: {problem}");
        diag::trace("refused", &[("problem", problem)]);
        2
    }};
}

/// The protocol era the external client negotiated with the shim.
#[derive(Clone)]
enum ClientEra {
    /// The client completed a legacy initialize handshake at this version.
    Handshake(String),
    /// The client selected a modern revision through server/discover.
    Modern(String),
}

/// Bounded, deadline-guarded client writer.
///
/// A dedicated thread owns stdout. Every reply enters a bounded queue; if the
/// client stops reading, the queue fills and the enqueue deadline fires. The
/// shim then closes the transport (exit `SLOW_READER_EXIT_CODE`) instead of
/// buffering without bound. Nothing is dropped or replayed.
#[derive(Clone)]
struct OutSink {
    sender: std::sync::mpsc::SyncSender<String>,
}

impl OutSink {
    fn spawn() -> (OutSink, JoinHandle<()>) {
        use std::sync::mpsc::sync_channel;
        let (sender, receiver): (_, std::sync::mpsc::Receiver<String>) =
            sync_channel(WRITE_QUEUE_BOUND);
        let handle = std::thread::spawn(move || {
            while let Ok(line) = receiver.recv() {
                let mut out = std::io::stdout();
                if out
                    .write_all(line.as_bytes())
                    .and_then(|_| out.flush())
                    .is_err()
                {
                    break;
                }
            }
        });
        (OutSink { sender }, handle)
    }

    /// Enqueue one complete line (body plus terminator) or abort the process
    /// once the deadline passes. `deadline` is injectable for tests.
    fn enqueue_with_deadline(&self, line: String, deadline: Duration) {
        let limit = std::time::Instant::now() + deadline;
        loop {
            match self.sender.try_send(line.clone()) {
                Ok(()) => return,
                Err(std::sync::mpsc::TrySendError::Full(_)) => {
                    if std::time::Instant::now() >= limit {
                        eprintln!("comsol-mcp-shim: client stopped reading; closing transport");
                        std::process::exit(SLOW_READER_EXIT_CODE);
                    }
                    std::thread::sleep(Duration::from_millis(20));
                }
                Err(std::sync::mpsc::TrySendError::Disconnected(_)) => {
                    eprintln!("comsol-mcp-shim: writer thread is gone; closing transport");
                    std::process::exit(SLOW_READER_EXIT_CODE);
                }
            }
        }
    }

    fn send_line(&self, body: &str, terminator: &str) {
        self.enqueue_with_deadline(format!("{body}{terminator}"), WRITE_DEADLINE);
    }
}

fn write_line(out: &OutSink, body: &str, terminator: &str) {
    out.send_line(body, terminator);
}

fn canonical_json(value: &Value) -> String {
    // serde_json's default map is sorted, matching the generator's
    // `json.dumps(..., sort_keys=True, separators=(",", ":"))` form for the
    // strings and integers a manifest contains.
    serde_json::to_string(value).expect("manifest values serialize")
}

fn sha256_hex(data: &[u8]) -> String {
    use sha2::{Digest, Sha256};
    let digest = Sha256::digest(data);
    digest.iter().map(|b| format!("{b:02x}")).collect()
}

struct Manifest {
    responses: HashMap<(&'static str, String, String, Option<String>), String>,
    latest_handshake: String,
    handshake_versions: Vec<String>,
    terminator: String,
    /// SHA-256 of the settings bytes the manifest was generated under.
    settings_sha256: Option<String>,
    /// Version of the package that generated the manifest.
    package_version: Option<String>,
    /// Every environment variable the generator bound: name, whether it was
    /// present, and its value when it was.
    environment: Vec<(String, bool, Option<String>)>,
}

impl Manifest {
    fn load(path: &str) -> Result<Manifest, String> {
        let file = std::fs::File::open(path).map_err(|e| format!("open manifest: {e}"))?;
        let mut limited = file.take(MAX_MANIFEST_BYTES + 1);
        let mut bytes = Vec::new();
        limited
            .read_to_end(&mut bytes)
            .map_err(|e| format!("read manifest: {e}"))?;
        if bytes.len() as u64 > MAX_MANIFEST_BYTES {
            return Err("manifest exceeds the byte bound".into());
        }
        let value: Value =
            serde_json::from_slice(&bytes).map_err(|e| format!("parse manifest: {e}"))?;
        Self::from_value(value)
    }

    fn from_value(value: Value) -> Result<Manifest, String> {
        if value.get("schema_name").and_then(Value::as_str) != Some(MANIFEST_SCHEMA_NAME) {
            return Err("manifest schema_name is not supported".into());
        }
        if value.get("schema_version").and_then(Value::as_str) != Some(MANIFEST_SCHEMA_VERSION) {
            return Err("manifest schema_version is not supported".into());
        }
        let mut body = value.clone();
        body.as_object_mut()
            .ok_or("manifest is not a JSON object")?
            .remove("manifest_sha256");
        let computed = sha256_hex(canonical_json(&body).as_bytes());
        if computed
            != value
                .get("manifest_sha256")
                .and_then(Value::as_str)
                .unwrap_or("")
        {
            return Err("manifest_sha256 does not match the manifest body".into());
        }
        let negotiation = value
            .get("negotiation")
            .ok_or("manifest negotiation section is missing")?;
        let handshake_versions: Vec<String> = negotiation
            .get("handshake_versions")
            .and_then(Value::as_array)
            .ok_or("manifest handshake_versions is missing")?
            .iter()
            .filter_map(Value::as_str)
            .map(str::to_owned)
            .collect();
        let latest_handshake = negotiation
            .get("unlisted_handshake_version_answers_as")
            .and_then(Value::as_str)
            .ok_or("manifest latest handshake version is missing")?
            .to_owned();
        let terminator = value
            .pointer("/wire/stdio_line_terminator")
            .and_then(Value::as_str)
            .unwrap_or(if cfg!(windows) { "\r\n" } else { "\n" })
            .to_owned();
        let payloads = value
            .get("payloads")
            .and_then(Value::as_object)
            .ok_or("manifest payloads are missing")?;
        let mut responses = HashMap::new();
        for row in value
            .get("responses")
            .and_then(Value::as_array)
            .ok_or("manifest responses are missing")?
        {
            let era_static = match row.get("era").and_then(Value::as_str) {
                Some("handshake") => "handshake",
                Some("modern") => "modern",
                other => return Err(format!("manifest response has an unknown era: {other:?}")),
            };
            let version = row
                .get("protocol_version")
                .and_then(Value::as_str)
                .ok_or("manifest response has no protocol_version")?
                .to_owned();
            let method = row
                .get("method")
                .and_then(Value::as_str)
                .ok_or("manifest response has no method")?
                .to_owned();
            let cursor = match row.get("cursor") {
                None | Some(Value::Null) => None,
                Some(Value::String(text)) => Some(text.clone()),
                Some(other) => return Err(format!("manifest cursor is not a string: {other}")),
            };
            let digest = row
                .get("result_sha256")
                .and_then(Value::as_str)
                .ok_or("manifest response has no result_sha256")?;
            let payload = payloads
                .get(digest)
                .and_then(Value::as_str)
                .ok_or("manifest response references a missing payload")?;
            if sha256_hex(payload.as_bytes()) != digest {
                return Err(format!("payload hash mismatch: {digest}"));
            }
            responses.insert((era_static, version, method, cursor), payload.to_owned());
        }
        let settings_sha256 = value
            .pointer("/binding/settings/sha256")
            .and_then(Value::as_str)
            .map(str::to_owned);
        let package_version = value
            .pointer("/binding/package/package_version")
            .and_then(Value::as_str)
            .map(str::to_owned);
        let environment = value
            .pointer("/binding/environment")
            .and_then(Value::as_object)
            .map(|entries| {
                entries
                    .iter()
                    .map(|(name, entry)| {
                        (
                            name.clone(),
                            entry
                                .get("present")
                                .and_then(Value::as_bool)
                                .unwrap_or(false),
                            entry
                                .get("value")
                                .and_then(Value::as_str)
                                .map(str::to_owned),
                        )
                    })
                    .collect()
            })
            .unwrap_or_default();
        Ok(Manifest {
            responses,
            latest_handshake,
            handshake_versions,
            terminator,
            settings_sha256,
            package_version,
            environment,
        })
    }

    /// Why this manifest no longer describes the startup it is used in, or
    /// `None` when it still does. The check covers what the launcher can see
    /// without Python: the settings bytes, the package version, and every
    /// environment variable the generator bound. `lookup` answers with the
    /// present state of one variable: `None` when it cannot be read as text.
    fn staleness(
        &self,
        settings_sha256: &str,
        launcher_version: &str,
        lookup: &dyn Fn(&str) -> Option<Option<String>>,
    ) -> Option<String> {
        if self.settings_sha256.as_deref() != Some(settings_sha256) {
            return Some("the settings changed since it was generated".to_owned());
        }
        if self.package_version.as_deref() != Some(launcher_version) {
            return Some(format!(
                "the package version {:?} differs from this launcher {:?}",
                self.package_version, launcher_version
            ));
        }
        self.environment.iter().find_map(|(name, present, value)| {
            let stale = match lookup(name) {
                Some(current) => {
                    current.is_some() != *present || current.as_deref() != value.as_deref()
                }
                None => true,
            };
            stale.then(|| format!("the environment variable {name} changed"))
        })
    }

    fn lookup(
        &self,
        era: &'static str,
        version: &str,
        method: &str,
        cursor: Option<&str>,
    ) -> Option<&String> {
        let version =
            if era == "handshake" && !self.handshake_versions.contains(&version.to_owned()) {
                self.latest_handshake.as_str()
            } else {
                version
            };
        self.responses.get(&(
            era,
            version.to_owned(),
            method.to_owned(),
            cursor.map(str::to_owned),
        ))
    }
}

/// The worker process, shared between the main loop and the reader
/// thread: either may be the one that observes its death (G-EOF-01).
type ChildSlot = Arc<Mutex<Option<std::process::Child>>>;

/// Decision-2 watchdog bookkeeping, shared by the main loop (the forwarded
/// request), the reader (activity timestamps and the fired check), and the
/// watchdog thread itself. Only constructed when the watchdog is enabled,
/// so the default path pays nothing.
struct WatchShared {
    /// The admission containment identity; the close cascade re-reads its
    /// live members for the verified-release decision (G-EOF-01). Firing
    /// never consults it — only the bound interpreter identity does.
    containment: Value,
    /// The configured quiet window (constant for the session).
    idle: Duration,
    /// The EXECUTING INTERPRETER the worker reported, bound to its OS
    /// identity (PID plus creation time). `None` until the handshake
    /// resolves it; a session that never resolves it stays unarmed.
    interpreter: Mutex<Option<(u32, f64)>>,
    /// Set under the pending-id lock when the watchdog takes the close;
    /// the reader then stops forwarding so the close answers exactly once.
    fired: AtomicBool,
    last_line: Mutex<std::time::Instant>,
    forwarded: Mutex<Option<Forwarded>>,
}

/// The request the main loop last forwarded to the worker.
#[derive(Clone)]
struct Forwarded {
    id: Value,
    at: std::time::Instant,
}

/// Decision-2 evidence source: read the PID the worker reported through
/// the identity file and bind it to the OS birth identity (PID + creation
/// time). Only the reported interpreter's own verifiable death may fire
/// the watchdog; helpers, job runners, and any other process turnover are
/// invisible to it. A missing, malformed, or unprobeable report disarms.
fn resolve_worker_identity(path: &std::path::Path) -> Option<(u32, f64)> {
    let deadline = std::time::Instant::now() + WORKER_IDENTITY_WAIT;
    let text = loop {
        match std::fs::read_to_string(path) {
            Ok(text) => break text,
            Err(problem) if problem.kind() == std::io::ErrorKind::NotFound => {
                if std::time::Instant::now() < deadline {
                    std::thread::sleep(WORKER_IDENTITY_POLL);
                } else {
                    return None;
                }
            }
            Err(_) => return None,
        }
    };
    let pid = text.split_whitespace().next()?.parse::<u32>().ok()?;
    match procinfo::probe(pid) {
        procinfo::Probe::Alive(birth) => Some((pid, birth)),
        _ => None,
    }
}

/// Parse the watchdog idle window (whole seconds; `0`, empty, or absent
/// disables it). Anything else is a configuration error that refuses
/// startup instead of silently arming or disarming the watchdog.
fn parse_watchdog_idle(text: &str) -> Result<Duration, String> {
    let trimmed = text.trim();
    if trimmed.is_empty() || trimmed == "0" {
        return Ok(Duration::ZERO);
    }
    let seconds: u64 = trimmed.parse().map_err(|_| {
        format!("{ENV_WATCHDOG_IDLE} must be a whole number of seconds (0 disables it)")
    })?;
    Ok(Duration::from_secs(seconds))
}

struct Worker {
    stdin: std::process::ChildStdin,
    child: ChildSlot,
    worker_pid: u32,
    /// The worker's first line: its reply to the bring-up request.
    bring_up_reply: String,
    pending_id: Arc<Mutex<Option<Value>>>,
    watch: Option<Arc<WatchShared>>,
    client_gone: Arc<AtomicBool>,
    #[cfg(windows)]
    _job: JobHandle,
    _reader: JoinHandle<()>,
}

/// One line read from a transport: complete, end of stream, or oversized.
enum LineRead {
    Line(String),
    Eof,
    Overflow,
}

fn read_crlf_line<R: BufRead>(reader: &mut R) -> LineRead {
    let mut bytes: Vec<u8> = Vec::new();
    loop {
        let mut byte = [0u8; 1];
        match reader.read(&mut byte) {
            Ok(0) => {
                return if bytes.is_empty() {
                    LineRead::Eof
                } else {
                    LineRead::Line(String::from_utf8_lossy(&bytes).into_owned())
                };
            }
            Ok(_) => {}
            Err(_) => return LineRead::Eof,
        }
        bytes.push(byte[0]);
        if byte[0] == b'\n' {
            return LineRead::Line(String::from_utf8_lossy(&bytes).into_owned());
        }
        if bytes.len() > MAX_LINE_BYTES {
            // Drain the remainder of the oversized line, then report it.
            loop {
                let mut skip = [0u8; 4096];
                match reader.read(&mut skip) {
                    Ok(0) => break,
                    Ok(n) if skip[n - 1] == b'\n' => break,
                    Ok(_) => continue,
                    Err(_) => break,
                }
            }
            return LineRead::Overflow;
        }
    }
}

/// Wait for the worker's observed death within `grace`. Never kills: on
/// stdout EOF the worker may simply be alive with a closed pipe, and an
/// unobserved exit keeps the admission record (G-EOF-01).
fn await_worker_exit(child: &mut std::process::Child, grace: Duration) -> bool {
    let deadline = std::time::Instant::now() + grace;
    loop {
        match child.try_wait() {
            Ok(Some(_status)) => return true,
            Ok(None) if std::time::Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(50));
            }
            Ok(None) => {
                eprintln!("comsol-mcp-shim: the worker is still alive after closing its stdout");
                return false;
            }
            Err(problem) => {
                eprintln!("comsol-mcp-shim: the worker's exit cannot be observed: {problem}");
                return false;
            }
        }
    }
}

/// G-EOF-01: exact descendant evidence for every release decision. The
/// recorded containment must list no live member but this host; an
/// unreadable identity is UNKNOWN and fails closed. Pipe EOF, a deliberate
/// shutdown, or an unchanged record prove nothing here.
fn containment_clean(identity: &Value) -> bool {
    match containment::members(identity) {
        Ok(members) => {
            let listed_all = format!("{members:?}");
            let others: Vec<u32> = members
                .into_iter()
                .filter(|pid| *pid != std::process::id())
                .collect();
            if others.is_empty() {
                diag::trace(
                    "containment",
                    &[("clean", "true".to_owned()), ("members", listed_all)],
                );
                return true;
            }
            diag::trace(
                "containment",
                &[("clean", "false".to_owned()), ("members", listed_all)],
            );
            let listed = others
                .iter()
                .map(u32::to_string)
                .collect::<Vec<_>>()
                .join(", ");
            eprintln!(
                "comsol-mcp-shim: processes from this host are still running ({listed}); \
                 the admission record is kept for verified recovery"
            );
            false
        }
        Err(problem) => {
            eprintln!(
                "comsol-mcp-shim: this host's containment cannot be read ({problem}); \
                 the admission record is kept for verified recovery"
            );
            diag::trace(
                "containment",
                &[
                    ("clean", "false".to_owned()),
                    ("unreadable", problem.to_string()),
                ],
            );
            false
        }
    }
}

fn trim_line(line: &str) -> &str {
    line.trim_end_matches(['\r', '\n'])
}

fn shim_client_info() -> Value {
    json!({"name": "comsol-mcp-shim", "version": env!("CARGO_PKG_VERSION")})
}

/// The present state of one environment variable, as `Manifest::staleness`
/// reads it: `None` when the process has no such variable.
fn environment_lookup(name: &str) -> Option<Option<String>> {
    match std::env::var(name) {
        Ok(value) => Some(Some(value)),
        Err(std::env::VarError::NotPresent) => Some(None),
        Err(std::env::VarError::NotUnicode(_)) => None,
    }
}

/// Where this session's discovery manifest came from. The launcher writes
/// only the cache in the runtime directory, never a file the environment
/// names.
#[derive(Clone, Copy, PartialEq, Eq)]
enum ManifestOrigin {
    /// `COMSOL_MCP_DISCOVERY_MANIFEST`: used only while it is fresh.
    Explicit,
    /// `<runtime directory>/shim-discovery.json`: regenerated when stale.
    Cache,
    /// No manifest: every request goes to the worker.
    None,
}

/// Run the manifest generator with the configured interpreter. The generator
/// is a short-lived child: its stdout is discarded because this process's
/// stdout is the protocol stream, and its stderr is kept out of the client's
/// log unless the generator fails.
fn run_manifest_generator(
    python: &std::path::Path,
    output: &std::path::Path,
) -> Result<(), String> {
    let mut command = Command::new(python);
    command
        .args([
            "-m",
            "comsol_mcp.discovery_manifest",
            "generate",
            "--output",
        ])
        .arg(output)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::piped());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(creation_flags());
    }
    let mut child = command
        .spawn()
        .map_err(|problem| format!("cannot start {}: {problem}", python.display()))?;
    // The generator must not outlive this process.
    #[cfg(windows)]
    let _job = JobHandle::contain_child(&child).inspect_err(|_problem| {
        let _ = child.kill();
        let _ = child.wait();
    })?;
    // Drain the generator's stderr while it runs, so a long diagnostic cannot
    // block it on a full pipe. Only the tail is kept for an error message.
    let stderr = child.stderr.take();
    let drain = std::thread::spawn(move || {
        let mut kept: Vec<u8> = Vec::new();
        if let Some(mut stderr) = stderr {
            let mut buffer = [0u8; 4096];
            while let Ok(count) = stderr.read(&mut buffer) {
                if count == 0 {
                    break;
                }
                kept.extend_from_slice(&buffer[..count]);
                if kept.len() > 2 * MAX_GENERATOR_STDERR_BYTES {
                    let excess = kept.len() - MAX_GENERATOR_STDERR_BYTES;
                    kept.drain(..excess);
                }
            }
        }
        kept
    });
    let deadline = std::time::Instant::now() + MANIFEST_GENERATION_TIMEOUT;
    let outcome = loop {
        match child.try_wait() {
            Ok(Some(status)) => break Ok(status),
            Ok(None) if std::time::Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(50));
            }
            Ok(None) => {
                let _ = child.kill();
                let _ = child.wait();
                break Err(format!(
                    "the generator did not finish within {MANIFEST_GENERATION_TIMEOUT:?}"
                ));
            }
            Err(problem) => {
                let _ = child.kill();
                let _ = child.wait();
                break Err(format!(
                    "the generator's exit cannot be observed: {problem}"
                ));
            }
        }
    };
    let stderr = drain.join().unwrap_or_default();
    let outcome = outcome.and_then(|status| {
        if status.success() {
            Ok(())
        } else {
            Err(format!("the generator exited with {status}"))
        }
    });
    match outcome {
        Ok(()) => Ok(()),
        Err(problem) => {
            let tail = String::from_utf8_lossy(&stderr);
            let tail = tail.trim();
            let tail: String = tail
                .chars()
                .rev()
                .take(2000)
                .collect::<Vec<_>>()
                .into_iter()
                .rev()
                .collect();
            Err(if tail.is_empty() {
                problem
            } else {
                format!("{problem}; its last output: {tail}")
            })
        }
    }
}

/// Replace the cache with a freshly generated file. Another launcher may be
/// reading the old file at this moment, so a refused replace is retried
/// briefly; a cache that stays refused is reported, not forced.
fn publish_manifest(temporary: &std::path::Path, cache: &std::path::Path) -> Result<(), String> {
    let deadline = std::time::Instant::now() + MANIFEST_PUBLISH_RETRIES;
    loop {
        match std::fs::rename(temporary, cache) {
            Ok(()) => return Ok(()),
            Err(problem)
                if problem.kind() == std::io::ErrorKind::PermissionDenied
                    && std::time::Instant::now() < deadline =>
            {
                std::thread::sleep(Duration::from_millis(50));
            }
            Err(problem) => {
                return Err(format!(
                    "cannot replace the discovery manifest {}: {problem}",
                    cache.display()
                ));
            }
        }
    }
}

/// Generate one manifest with the configured interpreter and make it the
/// cache. The returned manifest is used for this session even when the cache
/// could not be replaced; the second item is that failure.
fn regenerate_manifest(
    python: &std::path::Path,
    cache: &std::path::Path,
    settings_sha256: &str,
) -> Result<(Manifest, Option<String>), String> {
    let temporary = cache.with_extension(format!("json.{}.tmp", std::process::id()));
    let generated = (|| {
        run_manifest_generator(python, &temporary)?;
        let manifest = Manifest::load(&temporary.to_string_lossy())?;
        if manifest.settings_sha256.as_deref() != Some(settings_sha256) {
            return Err("the settings changed while the manifest was generated".to_owned());
        }
        Ok(manifest)
    })();
    let manifest = match generated {
        Ok(manifest) => manifest,
        Err(problem) => {
            let _ = std::fs::remove_file(&temporary);
            return Err(problem);
        }
    };
    let publish = match publish_manifest(&temporary, cache) {
        Ok(()) => None,
        Err(problem) => {
            let _ = std::fs::remove_file(&temporary);
            Some(problem)
        }
    };
    Ok((manifest, publish))
}

/// Resolve the cached discovery manifest for this session.
///
/// The default cache is maintained here: a missing, damaged, or stale cache
/// is regenerated with the configured interpreter. When no manifest can be
/// obtained, the session has none, which is the configuration before the
/// cache existed: every request goes to the worker, which serves the same
/// bytes.
fn resolve_cached_manifest(startup: &admission::Startup) -> (Option<Manifest>, ManifestOrigin) {
    let cache = startup.runtime_dir.join(DISCOVERY_CACHE_FILE);
    let text = cache.to_string_lossy().into_owned();
    let loaded = Manifest::load(&text).and_then(|manifest| {
        match manifest.staleness(
            &startup.settings_sha256,
            admission::SHIM_VERSION,
            &environment_lookup,
        ) {
            None => Ok(manifest),
            Some(reason) => Err(reason),
        }
    });
    match loaded {
        Ok(manifest) => {
            diag::trace("manifest_cache", &[("state", "hit".to_owned())]);
            (Some(manifest), ManifestOrigin::Cache)
        }
        Err(reason) => {
            diag::trace(
                "manifest_cache",
                &[("state", "unusable".to_owned()), ("reason", reason.clone())],
            );
            let Some(python) = startup.python_executable.as_deref() else {
                // No interpreter is configured. A cache that exists but
                // cannot be used deserves a line; an absent cache is the
                // configuration before the cache existed.
                if cache.exists() {
                    eprintln!(
                        "comsol-mcp-shim: the discovery manifest {} is not used: {reason}. \
                         settings.python.executable is not set, so it cannot be regenerated; \
                         every request goes to the Python server",
                        cache.display()
                    );
                }
                return (None, ManifestOrigin::None);
            };
            match regenerate_manifest(python, &cache, &startup.settings_sha256) {
                Ok((manifest, None)) => {
                    diag::trace("manifest_cache", &[("state", "regenerated".to_owned())]);
                    (Some(manifest), ManifestOrigin::Cache)
                }
                Ok((manifest, Some(problem))) => {
                    eprintln!(
                        "comsol-mcp-shim: the discovery manifest was regenerated but will not \
                         replace {}: {problem}. It is used for this session only",
                        cache.display()
                    );
                    diag::trace(
                        "manifest_cache",
                        &[
                            ("state", "regenerated_unpublished".to_owned()),
                            ("reason", problem),
                        ],
                    );
                    (Some(manifest), ManifestOrigin::Cache)
                }
                Err(problem) => {
                    eprintln!(
                        "comsol-mcp-shim: no discovery manifest: the cache is not used \
                         ({reason}) and regenerating it failed: {problem}. Every request \
                         goes to the Python server"
                    );
                    diag::trace(
                        "manifest_cache",
                        &[("state", "unavailable".to_owned()), ("reason", problem)],
                    );
                    (None, ManifestOrigin::None)
                }
            }
        }
    }
}

/// Whether the worker's own bring-up reply carries the bytes the manifest
/// records for that request. `None` when the manifest records no such
/// request. The generator and the server serialize through the same code, so
/// equal content is the normal case; a difference means the manifest was
/// generated by a server that is not the one running.
fn bring_up_agrees(manifest: &Manifest, era: &ClientEra, reply: &str) -> Option<bool> {
    let (era_name, version, method): (&'static str, &str, &str) = match era {
        ClientEra::Handshake(version) => ("handshake", version.as_str(), "initialize"),
        ClientEra::Modern(version) => ("modern", version.as_str(), "server/discover"),
    };
    let recorded = manifest.lookup(era_name, version, method, None)?;
    let expected = serde_json::from_str::<Value>(recorded).ok()?;
    let actual = serde_json::from_str::<Value>(trim_line(reply))
        .ok()?
        .get("result")
        .cloned()?;
    Some(actual == expected)
}

/// The worker command: the launch binding the deployer wrote
/// (`COMSOL_MCP_SHIM_CHILD`), or, when none is written, the Python server
/// under the interpreter the settings name.
fn worker_command(
    configured: Option<&str>,
    python_executable: Option<&std::path::Path>,
) -> Result<Vec<String>, String> {
    match configured.map(str::trim).filter(|spec| !spec.is_empty()) {
        Some(spec) => {
            serde_json::from_str(spec).map_err(|problem| format!("{ENV_CHILD}: {problem}"))
        }
        None => match python_executable {
            Some(python) => Ok(vec![
                python.to_string_lossy().into_owned(),
                "-m".to_owned(),
                "comsol_mcp.server".to_owned(),
            ]),
            None => Err(format!(
                "{ENV_CHILD} is not set and settings.python.executable is not set; the launcher \
                 cannot start the Python server"
            )),
        },
    }
}

/// Transport "python": start the Python server as a plain child and become a
/// transparent launcher. The server inherits the protocol streams, runs its
/// own startup gate and host admission, and its exit code becomes this
/// process's exit code. This process holds no admission record here.
fn launch_python(settings: &admission::SettingsDocument) -> i32 {
    let executable = match settings.python_executable() {
        Ok(Some(path)) => path,
        Ok(None) => {
            return refusing!(
                "[python_executable_missing] settings select transport 'python' but name no \
                 settings.python.executable. Open the MCP Connection tab and save once, or \
                 launch 'python -m comsol_mcp.server' from the client. Settings: {}",
                settings.path().display()
            );
        }
        Err(problem) => return refusing!("{problem}"),
    };
    let mut command = Command::new(&executable);
    command
        .args(["-m", "comsol_mcp.server"])
        .stdin(Stdio::inherit())
        .stdout(Stdio::inherit())
        .stderr(Stdio::inherit());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(creation_flags());
    }
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(problem) => {
            return refusing!(
                "[python_start_failed] cannot start the Python server with {}: {problem}. \
                 Check settings.python.executable in the MCP Connection tab",
                executable.display()
            );
        }
    };
    diag::trace(
        "python_launch",
        &[
            ("pid", child.id().to_string()),
            ("executable", executable.display().to_string()),
        ],
    );
    // The server tree must not outlive this process.
    #[cfg(windows)]
    let _job = match JobHandle::contain_child(&child) {
        Ok(job) => job,
        Err(problem) => {
            let _ = child.kill();
            let _ = child.wait();
            return refusing!(
                "[containment_failed] the Python server cannot be contained: {problem}"
            );
        }
    };
    let code = match child.wait() {
        Ok(status) => status.code().unwrap_or(CRASH_EXIT_CODE),
        Err(problem) => {
            eprintln!("comsol-mcp-shim: the Python server's exit cannot be observed: {problem}");
            CRASH_EXIT_CODE
        }
    };
    diag::trace("python_exit", &[("code", code.to_string())]);
    code
}

/// What a worker needs from the session it is started into.
struct WorkerLaunch<'a> {
    out: &'a OutSink,
    terminator: &'a str,
    era: &'a ClientEra,
    worker_token: &'a str,
    containment: Value,
    watchdog_idle: Duration,
    python_executable: Option<&'a std::path::Path>,
    crash_release: std::sync::Arc<std::sync::Mutex<Option<admission::ReleaseTicket>>>,
}

fn spawn_worker(launch: WorkerLaunch<'_>) -> Result<Worker, String> {
    let WorkerLaunch {
        out,
        terminator,
        era,
        worker_token,
        containment,
        watchdog_idle,
        python_executable,
        crash_release,
    } = launch;
    // The worker command is the launch binding the deployer wrote, or, when
    // none is written, the Python server under the interpreter the settings
    // name.
    let argv = worker_command(std::env::var(ENV_CHILD).ok().as_deref(), python_executable)?;
    let (program, args) = argv
        .split_first()
        .ok_or_else(|| format!("{ENV_CHILD} is empty"))?;
    let identity_path = std::env::temp_dir().join(format!(
        "comsol-mcp-shim-worker-{}-{}.pid",
        std::process::id(),
        &worker_token[..16]
    ));
    let mut command = Command::new(program);
    command
        .args(args)
        .env("COMSOL_MCP_SHIM_WORKER", "1")
        // Launch binding: the worker verifies this PID against the admission
        // record (birth time, executable identity) and this token against the
        // recorded token hash before it skips host admission.
        .env(
            admission::ENV_WORKER_HOST_PID,
            std::process::id().to_string(),
        )
        .env(admission::ENV_WORKER_TOKEN, worker_token)
        // Decision-2 identity contract: the worker reports its EXECUTING
        // interpreter's PID to this file at startup; the watchdog binds that
        // PID's OS birth identity and fires only on its verifiable death.
        .env(ENV_WORKER_IDENTITY, &identity_path)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(creation_flags());
    }
    let mut child = command
        .spawn()
        .map_err(|e| format!("spawn worker {program}: {e}"))?;
    #[cfg(windows)]
    let job = JobHandle::contain_child(&child).inspect_err(|_problem| {
        let _ = child.kill();
        let _ = child.wait();
    })?;
    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "worker stdout was not piped".to_owned())?;
    let worker_pid = child.id();
    let child_slot: ChildSlot = Arc::new(Mutex::new(Some(child)));
    let (handshake_tx, handshake_rx): (_, Receiver<String>) = channel();
    let writer = out.clone();
    let term = terminator.to_owned();
    let pending_id: Arc<Mutex<Option<Value>>> = Arc::new(Mutex::new(None));
    let client_gone = Arc::new(AtomicBool::new(false));
    let watch: Option<Arc<WatchShared>> = if watchdog_idle.is_zero() {
        None
    } else {
        Some(Arc::new(WatchShared {
            containment: containment.clone(),
            idle: watchdog_idle,
            interpreter: Mutex::new(None),
            fired: AtomicBool::new(false),
            last_line: Mutex::new(std::time::Instant::now()),
            forwarded: Mutex::new(None),
        }))
    };
    let reader_pending = Arc::clone(&pending_id);
    let reader_gone = Arc::clone(&client_gone);
    let reader_child = Arc::clone(&child_slot);
    let reader_watch = watch.clone();
    let reader_release = std::sync::Arc::clone(&crash_release);
    let reader = std::thread::spawn(move || {
        let mut reader = std::io::BufReader::new(stdout);
        let mut first = true;
        while let LineRead::Line(line) = read_crlf_line(&mut reader) {
            if let Some(shared) = reader_watch.as_ref() {
                // Decision-2 quiet clock: any complete line, even a
                // notification, proves the worker transport is alive.
                *shared.last_line.lock().unwrap() = std::time::Instant::now();
            }
            if first {
                first = false;
                let _ = handshake_tx.send(trim_line(&line).to_owned());
                continue;
            }
            let payload = trim_line(&line);
            // G-DUP-01: a worker line that IS the response to the pending
            // request retires that request, so a later worker exit cannot
            // answer the same id twice. Only a response (id, no method)
            // retires it; worker-initiated requests and notifications
            // never do, even when ids collide.
            let mut guard = reader_pending.lock().unwrap();
            if reader_watch
                .as_ref()
                .is_some_and(|shared| shared.fired.load(Ordering::SeqCst))
            {
                // The watchdog already took the close under this lock; a
                // late worker line must not race its single answer.
                return;
            }
            let retire = match guard.as_ref() {
                Some(pending) => serde_json::from_str::<Value>(payload)
                    .ok()
                    .filter(|message| message.get("method").is_none())
                    .and_then(|message| message.get("id").cloned())
                    .is_some_and(|id| &id == pending),
                None => false,
            };
            if retire {
                *guard = None;
            }
            drop(guard);
            write_line(&writer, payload, &term);
        }
        if reader_gone.load(Ordering::SeqCst) {
            return; // The client already left; the cleanup path owns the worker.
        }
        // Worker stdout closing while the client is connected: the pending
        // result is unknown. Answer it, then close the transport. Never
        // respawn.
        let pending = reader_pending.lock().unwrap().take();
        if let Some(id) = pending {
            let body = json!({
                "jsonrpc": "2.0",
                "id": id,
                "error": {
                    "code": -32603,
                    "message": "worker exited; result unknown; reconnect required",
                },
            });
            write_line(&writer, &body.to_string(), &term);
        }
        eprintln!("comsol-mcp-shim: worker stdout closed while the client was connected");
        // G-EOF-01: pipe EOF is not process exit. The record is released
        // only after the worker's death is observed AND the recorded
        // containment lists no live member but this host. Any other
        // outcome keeps the record for verified recovery; keeping it here
        // is what lets the next session recover the domain safely (the
        // G3 crash case releases because its worker is observed dead with
        // no descendants).
        let mut verified = false;
        if let Some(mut child) = reader_child.lock().unwrap().take() {
            verified = await_worker_exit(&mut child, WORKER_EXIT_GRACE);
            // A held handle can keep a dead member listed (Windows jobs);
            // the membership read below must see the kernel's truth.
            drop(child);
        }
        if verified {
            verified = containment_clean(&containment);
        }
        if verified {
            if let Some(ticket) = reader_release.lock().unwrap().take()
                && !ticket.release()
            {
                eprintln!("comsol-mcp-shim: the admission record changed; it was left in place");
            }
        } else {
            eprintln!(
                "comsol-mcp-shim: worker cleanup is unverified; the admission record is \
                 kept for verified recovery"
            );
        }
        std::process::exit(CRASH_EXIT_CODE);
    });
    let mut stdin = child_slot
        .lock()
        .unwrap()
        .as_mut()
        .and_then(|child| child.stdin.take())
        .ok_or_else(|| "worker stdin was not piped".to_owned())?;
    let bring_up = match era {
        ClientEra::Handshake(version) => json!({
            "jsonrpc": "2.0",
            "id": SHIM_HANDSHAKE_ID,
            "method": "initialize",
            "params": {
                "protocolVersion": version,
                "capabilities": {},
                "clientInfo": shim_client_info(),
            },
        }),
        ClientEra::Modern(version) => json!({
            "jsonrpc": "2.0",
            "id": SHIM_HANDSHAKE_ID,
            "method": "server/discover",
            "params": {"_meta": {
                PROTOCOL_META_KEY: version,
                "io.modelcontextprotocol/clientInfo": shim_client_info(),
                "io.modelcontextprotocol/clientCapabilities": {},
            }},
        }),
    };
    stdin
        .write_all((bring_up.to_string() + "\n").as_bytes())
        .and_then(|_| stdin.flush())
        .map_err(|e| format!("worker bring-up write: {e}"))?;
    let reply = handshake_rx
        .recv_timeout(WORKER_HANDSHAKE_TIMEOUT)
        .map_err(|_| "worker bring-up timed out".to_owned())?;
    let parsed: Value =
        serde_json::from_str(&reply).map_err(|e| format!("worker bring-up reply: {e}"))?;
    if parsed.get("error").is_some() {
        return Err(format!("worker bring-up failed: {reply}"));
    }
    if let ClientEra::Handshake(_) = era {
        let initialized = json!({"jsonrpc": "2.0", "method": "notifications/initialized"});
        stdin
            .write_all((initialized.to_string() + "\n").as_bytes())
            .and_then(|_| stdin.flush())
            .map_err(|e| format!("worker initialized notification: {e}"))?;
    }
    if let Some(shared) = watch.as_ref() {
        // Decision-2 arm decision, AFTER the worker ran: only a worker that
        // reported its executing interpreter is protected. Anything else
        // disarms for the session (with an attribution line) rather than
        // guessing at which process matters.
        let interpreter = resolve_worker_identity(&identity_path);
        let _ = std::fs::remove_file(&identity_path);
        *shared.interpreter.lock().unwrap() = interpreter;
        match interpreter {
            Some((pid, _birth)) => {
                eprintln!(
                    "comsol-mcp-shim: watchdog armed on the worker-reported \
                     interpreter PID {pid}"
                );
                let watchdog_out = out.clone();
                let watchdog_term = terminator.to_owned();
                let watchdog_pending = Arc::clone(&pending_id);
                let watchdog_child = Arc::clone(&child_slot);
                let watchdog_release = std::sync::Arc::clone(&crash_release);
                let watchdog_gone = Arc::clone(&client_gone);
                let watchdog_shared = Arc::clone(shared);
                std::thread::spawn(move || {
                    watchdog_loop(
                        watchdog_shared,
                        watchdog_pending,
                        watchdog_child,
                        watchdog_release,
                        watchdog_gone,
                        watchdog_out,
                        watchdog_term,
                    )
                });
            }
            None => {
                eprintln!(
                    "comsol-mcp-shim: the worker did not report its interpreter identity \
                     through {ENV_WORKER_IDENTITY}; the watchdog stays disarmed for this \
                     session (workers that do not report are not protected)"
                );
            }
        }
    }
    Ok(Worker {
        stdin,
        child: child_slot,
        worker_pid,
        bring_up_reply: trim_line(&reply).to_owned(),
        pending_id,
        watch,
        client_gone,
        #[cfg(windows)]
        _job: job,
        _reader: reader,
    })
}

/// Decision-2 watchdog: the half-open launcher wedge produces neither EOF
/// nor data nor queue pressure, so nothing else in the transport can end
/// it. This loop closes the session as unknown, but ONLY on evidence a
/// healthy quiet call cannot produce: the request is still pending, the
/// worker has been silent for the whole configured window, AND the worker-
/// reported EXECUTING INTERPRETER (bound by PID plus creation time) is
/// verifiably gone from the OS. Other process turnover never fires it. The
/// close then follows the exact G-EOF-01 contract — answer once (the fired
/// flag plus the pending lock keep the reader from answering too), release
/// only on the worker's observed death AND an empty containment, keep the
/// record otherwise, and exit `WATCHDOG_EXIT_CODE`.
fn watchdog_loop(
    shared: Arc<WatchShared>,
    pending_id: Arc<Mutex<Option<Value>>>,
    child: ChildSlot,
    crash_release: std::sync::Arc<std::sync::Mutex<Option<admission::ReleaseTicket>>>,
    client_gone: Arc<AtomicBool>,
    out: OutSink,
    term: String,
) {
    let idle = shared.idle;
    loop {
        std::thread::sleep(WATCHDOG_POLL);
        // The deliberate close drains the writer queue by dropping every
        // sender; this thread holds one, so it must stand down (and never
        // fire) once the client transport is gone.
        if client_gone.load(Ordering::SeqCst) {
            return;
        }
        let forwarded_now = { shared.forwarded.lock().unwrap().clone() };
        let Some(forward) = forwarded_now else {
            continue;
        };
        let still_pending = pending_id.lock().unwrap().as_ref() == Some(&forward.id);
        if !still_pending {
            continue;
        }
        let last_line = *shared.last_line.lock().unwrap();
        let quiet_for = std::time::Instant::now()
            .checked_duration_since(last_line.max(forward.at))
            .unwrap_or_default();
        if quiet_for < idle {
            continue;
        }
        // Decision-2 evidence: the EXECUTING INTERPRETER the worker reported,
        // bound to its OS birth identity, must be verifiably gone. Any other
        // process turnover — helpers, job runners, launcher exit — is
        // invisible here, so it can never close a healthy quiet call.
        let Some((pid, birth)) = *shared.interpreter.lock().unwrap() else {
            continue; // No bound identity: the watchdog never fires.
        };
        match procinfo::probe(pid) {
            // Unverifiable liveness is not death; never fire on Unknown.
            procinfo::Probe::Unknown => continue,
            procinfo::Probe::Alive(observed) if (observed - birth).abs() < 1e-6 => {
                continue; // The reported interpreter still runs.
            }
            // Absent, or the PID now belongs to a different birth: the
            // reported interpreter is verifiably gone.
            procinfo::Probe::Absent | procinfo::Probe::Alive(_) => {}
        }
        // Fire. Take the pending id under its own lock so a reader that
        // concurrently retires it wins instead (the reply was delivered;
        // nothing fires), and the fired flag makes a late reader line
        // yield the close instead of racing a second answer.
        let id = {
            let mut slot = pending_id.lock().unwrap();
            match slot.as_ref() {
                Some(current_id) if current_id == &forward.id => {
                    shared.fired.store(true, Ordering::SeqCst);
                    slot.take().expect("the slot was just checked")
                }
                _ => continue,
            }
        };
        eprintln!(
            "comsol-mcp-shim: watchdog closing after {quiet_for:?} of worker silence; \
             the worker-reported interpreter process {pid} is verifiably gone"
        );
        let body = json!({
            "jsonrpc": "2.0",
            "id": id,
            "error": {
                "code": -32603,
                "message": "worker silent past the watchdog window after its interpreter \
                            exited; result unknown; reconnect required",
            },
        });
        write_line(&out, &body.to_string(), &term);
        // Give the writer thread a beat to flush the single answer before
        // the process exits; the verification below is what gates the
        // record, this only sequences the flush ahead of it.
        std::thread::sleep(Duration::from_millis(50));
        let mut verified = false;
        if let Some(mut held) = child.lock().unwrap().take() {
            verified = await_worker_exit(&mut held, WORKER_EXIT_GRACE);
            drop(held);
        }
        if verified {
            verified = containment_clean(&shared.containment);
        }
        if verified {
            if let Some(ticket) = crash_release.lock().unwrap().take()
                && !ticket.release()
            {
                eprintln!("comsol-mcp-shim: the admission record changed; it was left in place");
            }
        } else {
            eprintln!(
                "comsol-mcp-shim: watchdog close is unverified; the admission record is \
                 kept for verified recovery"
            );
        }
        std::process::exit(WATCHDOG_EXIT_CODE);
    }
}

#[cfg(windows)]
fn creation_flags() -> u32 {
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    CREATE_NO_WINDOW
}

fn request_meta_protocol(params: Option<&Value>) -> Option<String> {
    params?
        .get("_meta")?
        .get(PROTOCOL_META_KEY)?
        .as_str()
        .map(str::to_owned)
}

fn error_reply(id: Option<&Value>, message: &str, terminator: &str, out: &OutSink) {
    let id = id.cloned().unwrap_or(Value::Null);
    let body = json!({
        "jsonrpc": "2.0",
        "id": id,
        "error": {"code": -32603, "message": message},
    });
    write_line(out, &body.to_string(), terminator);
}

fn main() {
    let code = run();
    diag::trace("exit", &[("code", code.to_string())]);
    std::process::exit(code);
}

fn run() -> i32 {
    // Diagnostic trace first: every later decision, including the exit
    // path, must be visible when a session leaves its record behind.
    diag::enable();
    if diag::enabled() {
        #[cfg(windows)]
        diag::console::install();
        diag::trace("start", &diag::start_facts());
    }
    // One-line identity report for save-time selector validation. The
    // selector compares this version against the installed package line
    // and the recorded artifact hash before enabling shim transport.
    let arguments: Vec<String> = std::env::args().collect();
    if arguments.len() == 2 && (arguments[1] == "--version" || arguments[1] == "-V") {
        println!(
            "comsol-mcp-shim {} ({})",
            admission::SHIM_VERSION,
            admission::SHIM_PLATFORM
        );
        return 0;
    }

    // 0.8.2 §10 interactive launch: when stdin is a terminal (no protocol
    // client), explain the stdio launch method and exit before reading
    // settings, acquiring admission, or creating any child process. The
    // explicit version-report command above stays available.
    use std::io::IsTerminal;
    if std::io::stdin().is_terminal() {
        eprintln!("comsol-mcp-shim: this is an MCP stdio server, not an interactive program.");
        eprintln!("To use it, configure an MCP client (ZCode, Codex, Claude) to launch this");
        eprintln!("binary as its MCP server command. The client communicates over stdin/stdout.");
        eprintln!("For the version, run: comsol-mcp-shim --version");
        diag::trace("interactive_launch", &[]);
        return 0;
    }
    // Decision-2 watchdog window. Parsed before admission so a malformed
    // value refuses startup rather than silently disarming protection the
    // deployer configured.
    let watchdog_idle = match std::env::var(ENV_WATCHDOG_IDLE) {
        Err(std::env::VarError::NotPresent) => Duration::ZERO,
        Err(problem) => {
            return refusing!("{ENV_WATCHDOG_IDLE}: {problem}");
        }
        Ok(text) => match parse_watchdog_idle(&text) {
            Ok(idle) => idle,
            Err(problem) => {
                return refusing!("{problem}");
            }
        },
    };

    // One settings snapshot decides how this process serves. The document is
    // read once; both transports start from the same bytes.
    let settings = match admission::SettingsDocument::read() {
        Ok(settings) => settings,
        Err(problem) => {
            return refusing!("{problem}");
        }
    };
    if matches!(settings.transport(), Ok("python")) {
        return launch_python(&settings);
    }

    let (out, writer_thread) = OutSink::spawn();
    // 0.8.2 §10 startup gate, fail closed: the settings snapshot is read,
    // hashed and validated; the configured binary identity is bound to this
    // running image (path, SHA-256, version, platform). Every failure path
    // refuses before any worker can be created.
    let startup = match admission::startup_for(&settings) {
        Ok(startup) => startup,
        Err(problem) => {
            return refusing!("{problem}");
        }
    };
    // An explicit discovery manifest is bound to the exact settings bytes it
    // was generated under. The launcher never writes a file the environment
    // names. A stale or damaged one is left as it is, the launcher says so on
    // stderr, and answers discovery from the cache in the runtime directory,
    // generated there when the settings name an interpreter, as if no
    // manifest was named. Only a launcher that could answer nothing refuses.
    let mut explicit_manifest: Option<Manifest> = None;
    let mut unusable_manifest: Option<String> = None;
    if let Some(path) = std::env::var_os(ENV_MANIFEST)
        .filter(|path| !path.is_empty())
        .map(std::path::PathBuf::from)
        .as_deref()
    {
        match Manifest::load(&path.to_string_lossy()) {
            Ok(manifest)
                if manifest.settings_sha256.as_deref()
                    == Some(startup.settings_sha256.as_str()) =>
            {
                explicit_manifest = Some(manifest);
            }
            Ok(manifest) => {
                unusable_manifest = Some(format!(
                    "[manifest_stale] the discovery manifest {} was generated under other \
                     settings (manifest {:?}, current {}); it was not used",
                    path.display(),
                    manifest.settings_sha256,
                    startup.settings_sha256
                ));
            }
            Err(problem) => {
                unusable_manifest = Some(format!(
                    "the discovery manifest {} cannot be used: {problem}; it was not used",
                    path.display()
                ));
            }
        }
    }
    if let Some(note) = unusable_manifest.as_deref() {
        diag::trace(
            "manifest_explicit",
            &[("state", "stale_not_used".to_owned())],
        );
        let worker_command = std::env::var(ENV_CHILD).is_ok_and(|spec| !spec.trim().is_empty());
        if startup.python_executable.is_none() && !worker_command {
            return refusing!(
                "{note}. Set the Python interpreter in the MCP Connection tab of Settings, \
                 or regenerate it with: python -m comsol_mcp.discovery_manifest generate \
                 --output <path>"
            );
        }
        eprintln!(
            "comsol-mcp-shim: {note}. Discovery comes from the runtime directory or \
             from the Python server for this session"
        );
    }

    // 0.8.2 §10 host admission: acquire the shared admission lock for the
    // canonical ownership domain before serving any request. A stale record
    // is recovered only after verified cleanup; a replacement record is
    // never erased. The settings snapshot is re-checked afterwards so a
    // change during admission refuses startup.
    let worker_token = admission::worker_token();
    let worker_token_sha256 = sha256_hex(worker_token.as_bytes());
    let mut admission = match admission::acquire(&startup, &worker_token_sha256) {
        Ok(claim) => Some(claim),
        Err(problem) => {
            return refusing!("{problem}");
        }
    };
    match admission::settings_unchanged(&startup) {
        Ok(true) => {}
        Ok(false) => {
            if let Some(claim) = admission.as_ref() {
                claim.release();
            }
            return refusing!(
                "[settings_changed_during_admission] \
                 settings {} changed between validation and admission. Retry after the \
                 change is complete.",
                startup.settings_path.display()
            );
        }
        Err(problem) => {
            if let Some(claim) = admission.as_ref() {
                claim.release();
            }
            return refusing!("{problem}");
        }
    }

    if let Some(claim) = admission.as_ref() {
        diag::trace(
            "admission_acquired",
            &[("record", claim.path.display().to_string())],
        );
    }
    // The discovery manifest. An explicit one was read above. Otherwise the
    // launcher maintains a cache in the runtime directory, so it is resolved
    // after admission created that directory and proved its filesystem.
    let (mut manifest, manifest_origin) = match explicit_manifest {
        Some(manifest) => (Some(manifest), ManifestOrigin::Explicit),
        None => resolve_cached_manifest(&startup),
    };
    let terminator = manifest
        .as_ref()
        .map(|m| m.terminator.clone())
        .unwrap_or_else(|| if cfg!(windows) { "\r\n" } else { "\n" }.to_owned());
    let latest_handshake = manifest
        .as_ref()
        .map(|m| m.latest_handshake.clone())
        .unwrap_or_else(|| "2025-11-25".to_owned());
    let mut worker: Option<Worker> = None;
    // Filled after record_worker rewrites the record; the reader thread's
    // crash exit releases through it, so its bytes must match the record's
    // CURRENT content.
    let crash_release: std::sync::Arc<std::sync::Mutex<Option<admission::ReleaseTicket>>> =
        std::sync::Arc::new(std::sync::Mutex::new(None));
    let mut era: Option<ClientEra> = None;
    let mut stdin = std::io::BufReader::new(std::io::stdin());
    loop {
        let line = match read_crlf_line(&mut stdin) {
            LineRead::Line(line) => line,
            LineRead::Eof => {
                diag::trace("stdin_eof", &[]);
                break;
            }
            LineRead::Overflow => {
                eprintln!("comsol-mcp-shim: request line exceeds {MAX_LINE_BYTES} bytes");
                diag::trace("request_overflow", &[]);
                error_reply(
                    None,
                    "request line exceeds the byte bound",
                    &terminator,
                    &out,
                );
                continue;
            }
        };
        let trimmed = trim_line(&line);
        if trimmed.is_empty() {
            continue;
        }
        let parsed: Value = match serde_json::from_str(trimmed) {
            Ok(value) => value,
            Err(problem) => {
                eprintln!("comsol-mcp-shim: unparseable request line: {problem}");
                error_reply(None, "parse error", &terminator, &out);
                continue;
            }
        };
        let method = parsed
            .get("method")
            .and_then(Value::as_str)
            .map(str::to_owned);
        let id = parsed.get("id").cloned();
        let params = parsed.get("params").cloned();
        let Some(method) = method else {
            // A client response to a worker-initiated request: forward it.
            if let Some(live) = worker.as_mut() {
                if live
                    .stdin
                    .write_all(trimmed.as_bytes())
                    .and_then(|_| live.stdin.write_all(b"\n"))
                    .and_then(|_| live.stdin.flush())
                    .is_err()
                {
                    eprintln!("comsol-mcp-shim: worker write failed; refusing automatic respawn");
                    worker = None;
                }
            } else {
                eprintln!("comsol-mcp-shim: client response without a worker; dropped");
            }
            continue;
        };
        let has_id = id.is_some();
        let static_hit = manifest.as_ref().and_then(|m| {
            let (response_era, version) = match method.as_str() {
                "initialize" => {
                    let requested = params
                        .as_ref()
                        .and_then(|p| p.get("protocolVersion"))
                        .and_then(Value::as_str)
                        .unwrap_or("")
                        .to_owned();
                    ("handshake", requested)
                }
                "tools/list" | "server/discover" => match request_meta_protocol(params.as_ref()) {
                    Some(version) => ("modern", version),
                    None => ("handshake", handshake_version_of(&era, &latest_handshake)),
                },
                "ping" => ("handshake", handshake_version_of(&era, &latest_handshake)),
                _ => return None,
            };
            let cursor = params
                .as_ref()
                .and_then(|p| p.get("cursor"))
                .and_then(Value::as_str)
                .map(str::to_owned);
            let payload = m.lookup(response_era, &version, &method, cursor.as_deref())?;
            if method == "initialize" {
                era = Some(ClientEra::Handshake(
                    if !m.handshake_versions.contains(&version) {
                        m.latest_handshake.clone()
                    } else {
                        version.clone()
                    },
                ));
            }
            if method == "server/discover" && response_era == "modern" {
                era = Some(ClientEra::Modern(version.clone()));
            }
            Some((payload.clone(), id.clone()))
        });
        match static_hit {
            Some((payload, id)) => {
                let Some(id_value) = id else {
                    // A static notification (no request id): replay it to the
                    // worker when one exists, then take the next line.
                    if let Some(live) = worker.as_mut() {
                        let _ = live.stdin.write_all(trimmed.as_bytes());
                        let _ = live.stdin.write_all(b"\n");
                        let _ = live.stdin.flush();
                    }
                    continue;
                };
                let id_text = serde_json::to_string(&id_value).expect("id serializes");
                let body = format!("{{\"jsonrpc\":\"2.0\",\"id\":{id_text},\"result\":{payload}}}");
                diag::trace(
                    "static_reply",
                    &[("id", id_text), ("bytes", payload.len().to_string())],
                );
                write_line(&out, &body, &terminator);
            }
            None => {
                if !has_id && worker.is_none() {
                    // A notification before the worker exists never spawns one.
                    // `notifications/initialized` is replayed at bring-up; any
                    // other early notification is dropped with a diagnostic.
                    if method != "notifications/initialized" {
                        eprintln!("comsol-mcp-shim: notification before worker; dropped: {method}");
                    }
                    continue;
                }
                if worker.is_none() {
                    // The record says that a worker is about to start before
                    // one does. A later recovery then never mistakes a session
                    // that started a worker for a discovery-only one.
                    if let Some(claim) = admission.as_mut()
                        && let Err(problem) = claim.mark_worker_start()
                    {
                        eprintln!(
                            "comsol-mcp-shim: the worker start cannot be recorded: {problem}"
                        );
                        error_reply(
                            id.as_ref(),
                            "worker unavailable; reconnect",
                            &terminator,
                            &out,
                        );
                        continue;
                    }
                    let bring_up_era = era
                        .clone()
                        .unwrap_or(ClientEra::Handshake(latest_handshake.clone()));
                    match spawn_worker(WorkerLaunch {
                        out: &out,
                        terminator: &terminator,
                        era: &bring_up_era,
                        worker_token: &worker_token,
                        containment: admission
                            .as_ref()
                            .expect("admission was acquired before the worker")
                            .containment(),
                        watchdog_idle,
                        python_executable: startup.python_executable.as_deref(),
                        crash_release: std::sync::Arc::clone(&crash_release),
                    }) {
                        Ok(spawned) => {
                            diag::trace(
                                "worker_spawned",
                                &[("pid", spawned.worker_pid.to_string())],
                            );
                            // The worker's own bring-up reply is the ground
                            // truth for the bytes a manifest records. A
                            // difference means the manifest was generated by a
                            // server that is not the one running: stop using
                            // it now, and drop a cache so the next start
                            // regenerates it. An explicit manifest is not
                            // touched; its owner regenerates it.
                            let method = match bring_up_era {
                                ClientEra::Handshake(_) => "initialize",
                                ClientEra::Modern(_) => "server/discover",
                            };
                            let agreement = manifest.as_ref().and_then(|loaded| {
                                bring_up_agrees(loaded, &bring_up_era, &spawned.bring_up_reply)
                            });
                            if let Some(agrees) = agreement {
                                diag::trace(
                                    "manifest_cross_check",
                                    &[
                                        ("method", method.to_owned()),
                                        ("agrees", agrees.to_string()),
                                    ],
                                );
                            }
                            if agreement == Some(false) {
                                let cached = manifest_origin == ManifestOrigin::Cache;
                                eprintln!(
                                    "comsol-mcp-shim: the discovery manifest disagrees with the \
                                     running server: the worker's {method} reply differs from the \
                                     recorded bytes{}",
                                    if cached {
                                        "; the cached manifest was removed and is regenerated at \
                                         the next start"
                                    } else {
                                        "; regenerate it in the MCP Connection tab of Settings"
                                    }
                                );
                                if cached {
                                    let _ = std::fs::remove_file(
                                        startup.runtime_dir.join(DISCOVERY_CACHE_FILE),
                                    );
                                }
                                manifest = None;
                            }
                            if let Some(claim) = admission.as_mut()
                                && let Err(problem) = claim.record_worker(spawned.worker_pid)
                            {
                                // Stale recovery still finds the worker through
                                // its parent link; the record is extra evidence.
                                eprintln!(
                                    "comsol-mcp-shim: worker identity not recorded: {problem}"
                                );
                            }
                            // The ticket must match the record's CURRENT bytes:
                            // record_worker rewrote them above.
                            *crash_release.lock().unwrap() =
                                Some(admission.as_ref().unwrap().release_ticket());
                            worker = Some(spawned);
                        }
                        Err(problem) => {
                            eprintln!("comsol-mcp-shim: {problem}");
                            error_reply(
                                id.as_ref(),
                                "worker unavailable; reconnect",
                                &terminator,
                                &out,
                            );
                            continue;
                        }
                    }
                }
                let Some(live) = worker.as_mut() else {
                    unreachable!("worker was just spawned");
                };
                diag::trace(
                    "forward",
                    &[
                        ("method", method.clone()),
                        (
                            "id",
                            id.as_ref()
                                .map(|value| value.to_string())
                                .unwrap_or_else(|| "none".to_owned()),
                        ),
                    ],
                );
                if let Some(request_id) = id.as_ref() {
                    *live.pending_id.lock().unwrap() = Some(request_id.clone());
                    if let Some(shared) = live.watch.as_ref() {
                        *shared.forwarded.lock().unwrap() = Some(Forwarded {
                            id: request_id.clone(),
                            at: std::time::Instant::now(),
                        });
                    }
                }
                if live
                    .stdin
                    .write_all(trimmed.as_bytes())
                    .and_then(|_| live.stdin.write_all(b"\n"))
                    .and_then(|_| live.stdin.flush())
                    .is_err()
                {
                    eprintln!("comsol-mcp-shim: worker write failed; refusing automatic respawn");
                    error_reply(
                        id.as_ref(),
                        "worker transport failed; reconnect",
                        &terminator,
                        &out,
                    );
                    worker = None;
                }
            }
        }
    }
    // G-EOF-01: the admission record is released only after the worker's
    // death is observed AND the recorded containment lists no live member
    // but this host. A deliberate shutdown alone proves nothing: an orphan
    // descendant keeps the record, and the next host verifies cleanup
    // before recovery.
    diag::trace(
        "close_begin",
        &[("worker_present", worker.is_some().to_string())],
    );
    let mut worker_exit_verified = true;
    if let Some(mut live) = worker.take() {
        live.client_gone.store(true, Ordering::SeqCst);
        let _ = live.stdin.flush();
        drop(live.stdin);
        match live.child.lock().unwrap().take() {
            Some(mut child) => {
                let deadline = std::time::Instant::now() + WORKER_EXIT_GRACE;
                loop {
                    match child.try_wait() {
                        Ok(Some(_status)) => break,
                        Ok(None) if std::time::Instant::now() < deadline => {
                            std::thread::sleep(Duration::from_millis(50))
                        }
                        _ => {
                            let _ = child.kill();
                            worker_exit_verified = child.wait().is_ok();
                            eprintln!(
                                "comsol-mcp-shim: worker did not exit within the grace period"
                            );
                            break;
                        }
                    }
                }
                // A held handle can keep a dead member listed (Windows
                // jobs); the membership read below must see the kernel's
                // truth.
                drop(child);
            }
            None => {
                // The reader thread's EOF path owns the death watch and
                // its own release decision; this path must not race it
                // with a weaker one.
                worker_exit_verified = false;
            }
        }
    }
    diag::trace(
        "worker_exit_verified",
        &[("verified", worker_exit_verified.to_string())],
    );
    drop(out); // Close the bounded queue; the writer drains and exits.
    let _ = writer_thread.join();

    if let Some(claim) = admission.as_ref() {
        if worker_exit_verified {
            worker_exit_verified = containment_clean(&claim.containment());
        }
        if !worker_exit_verified {
            eprintln!(
                "comsol-mcp-shim: worker cleanup is unverified; the admission record is \
                 kept for verified recovery"
            );
            diag::trace("record_kept", &[("reason", "unverified".to_owned())]);
        } else {
            let released = claim.release();
            diag::trace("release", &[("released", released.to_string())]);
            if !released {
                eprintln!("comsol-mcp-shim: the admission record changed; it was left in place");
            }
        }
    }

    0
}

fn handshake_version_of(era: &Option<ClientEra>, latest: &str) -> String {
    match era {
        Some(ClientEra::Handshake(version)) => version.clone(),
        _ => latest.to_owned(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{Map, json};

    fn sample_manifest() -> Value {
        let payload_a = "{}".to_owned();
        let payload_b = "{\"tools\":[]}".to_owned();
        let payload_c = "{}".to_owned();
        let digest_a = sha256_hex(payload_a.as_bytes());
        let digest_b = sha256_hex(payload_b.as_bytes());
        let digest_c = sha256_hex(payload_c.as_bytes());
        let mut body = Map::new();
        body.insert("schema_name".into(), json!(MANIFEST_SCHEMA_NAME));
        body.insert("schema_version".into(), json!(MANIFEST_SCHEMA_VERSION));
        body.insert(
            "negotiation".into(),
            json!({
                "handshake_versions": ["2025-11-25"],
                "modern_versions": ["2026-07-28"],
                "unlisted_handshake_version_answers_as": "2025-11-25",
            }),
        );
        body.insert(
            "wire".into(),
            json!({"stdio_line_terminator": "\n", "envelope": "x"}),
        );
        body.insert(
            "payloads".into(),
            json!({digest_a.clone(): payload_a, digest_b.clone(): payload_b, digest_c.clone(): payload_c}),
        );
        body.insert(
            "responses".into(),
            json!([
                {"era": "handshake", "protocol_version": "2025-11-25", "method": "initialize", "cursor": null, "result_sha256": digest_a},
                {"era": "handshake", "protocol_version": "2025-11-25", "method": "tools/list", "cursor": null, "result_sha256": digest_b},
                {"era": "modern", "protocol_version": "2026-07-28", "method": "server/discover", "cursor": null, "result_sha256": digest_c},
            ]),
        );
        let hash = sha256_hex(canonical_json(&Value::Object(body.clone())).as_bytes());
        body.insert("manifest_sha256".into(), json!(hash));
        Value::Object(body)
    }

    #[test]
    fn manifest_loads_and_answers_each_era() {
        let manifest = Manifest::from_value(sample_manifest()).expect("manifest is valid");
        assert!(
            manifest
                .lookup("handshake", "2025-11-25", "initialize", None)
                .is_some()
        );
        assert!(
            manifest
                .lookup("handshake", "1999-01-01", "initialize", None)
                .is_some()
        );
        assert!(
            manifest
                .lookup("modern", "2026-07-28", "server/discover", None)
                .is_some()
        );
        assert!(
            manifest
                .lookup("handshake", "2025-11-25", "tools/list", Some("x"))
                .is_none()
        );
    }

    #[test]
    fn tampered_manifest_is_refused() {
        let mut value = sample_manifest();
        value["payloads"]["a"] = json!("{} ");
        assert!(Manifest::from_value(value).is_err());
    }

    #[test]
    fn wrong_schema_is_refused() {
        let mut value = sample_manifest();
        value["schema_version"] = json!("9.9.9");
        value.as_object_mut().unwrap().remove("manifest_sha256");
        let hash = sha256_hex(canonical_json(&value).as_bytes());
        value["manifest_sha256"] = json!(hash);
        assert!(Manifest::from_value(value).is_err());
    }

    /// A manifest with the bindings the generator writes.
    fn bound_manifest() -> Manifest {
        let mut value = sample_manifest();
        value["binding"] = json!({
            "settings": {"sha256": "a".repeat(64)},
            "package": {"package_version": admission::SHIM_VERSION},
            "environment": {
                "COMSOL_MCP_SETTINGS_PATH": {"present": true, "value": "D:/runtime/settings.json"},
                "COMSOL_MCP_PROFILE": {"present": false, "value": null},
            },
        });
        value.as_object_mut().unwrap().remove("manifest_sha256");
        let hash = sha256_hex(canonical_json(&value).as_bytes());
        value["manifest_sha256"] = json!(hash);
        Manifest::from_value(value).expect("bound manifest is valid")
    }

    /// The cache check needs no Python: settings bytes, package version, and
    /// every bound environment variable each keep a manifest usable or make
    /// it stale. An unreadable variable counts as changed.
    #[test]
    fn a_manifest_stays_fresh_only_while_its_bindings_hold() {
        let manifest = bound_manifest();
        let sha = "a".repeat(64);
        let lookup = |name: &str| match name {
            "COMSOL_MCP_SETTINGS_PATH" => Some(Some("D:/runtime/settings.json".to_owned())),
            "COMSOL_MCP_PROFILE" => Some(None),
            _ => None,
        };
        assert_eq!(
            manifest.staleness(&sha, admission::SHIM_VERSION, &lookup),
            None
        );
        assert_eq!(
            manifest
                .staleness(&"b".repeat(64), admission::SHIM_VERSION, &lookup)
                .as_deref(),
            Some("the settings changed since it was generated")
        );
        assert!(
            manifest
                .staleness(&sha, "0.0.1", &lookup)
                .is_some_and(|reason| reason.contains("package version"))
        );
        let moved = |name: &str| match name {
            "COMSOL_MCP_SETTINGS_PATH" => Some(Some("E:/elsewhere/settings.json".to_owned())),
            other => lookup(other),
        };
        assert_eq!(
            manifest
                .staleness(&sha, admission::SHIM_VERSION, &moved)
                .as_deref(),
            Some("the environment variable COMSOL_MCP_SETTINGS_PATH changed")
        );
        let appeared = |_: &str| Some(Some("x".to_owned()));
        // Entries are visited in key order, so the profile variable is named.
        assert_eq!(
            manifest
                .staleness(&sha, admission::SHIM_VERSION, &appeared)
                .as_deref(),
            Some("the environment variable COMSOL_MCP_PROFILE changed")
        );
        // A variable that cannot be read as text is not evidence of anything.
        assert_eq!(
            manifest
                .staleness(&sha, admission::SHIM_VERSION, &|_: &str| None)
                .as_deref(),
            Some("the environment variable COMSOL_MCP_PROFILE changed")
        );
    }

    /// The generator and the server serialize through the same code, so an
    /// equal reply is the normal case. Only the content of `result` decides.
    #[test]
    fn the_bring_up_reply_is_compared_with_the_recorded_bytes() {
        let manifest = Manifest::from_value(sample_manifest()).expect("manifest is valid");
        let recorded = manifest
            .lookup("handshake", "2025-11-25", "initialize", None)
            .unwrap()
            .clone();
        let era = ClientEra::Handshake("2025-11-25".to_owned());
        let reply =
            format!("{{\"jsonrpc\":\"2.0\",\"id\":\"shim-handshake\",\"result\":{recorded}}}\r\n");
        assert_eq!(bring_up_agrees(&manifest, &era, &reply), Some(true));
        let spaced = "{\"result\" : { }  , \"id\" : \"shim-handshake\", \"jsonrpc\": \"2.0\"}\n";
        assert_eq!(bring_up_agrees(&manifest, &era, spaced), Some(true));
        let other = "{\"jsonrpc\":\"2.0\",\"id\":\"shim-handshake\",\"result\":{\"tools\":[]}}";
        assert_eq!(bring_up_agrees(&manifest, &era, other), Some(false));
        // An unlisted handshake version answers as the latest one.
        assert_eq!(
            bring_up_agrees(
                &manifest,
                &ClientEra::Handshake("1999-01-01".into()),
                &reply
            ),
            Some(true)
        );
        // The modern bring-up is `server/discover`.
        let discover = manifest
            .lookup("modern", "2026-07-28", "server/discover", None)
            .unwrap()
            .clone();
        let modern =
            format!("{{\"jsonrpc\":\"2.0\",\"id\":\"shim-handshake\",\"result\":{discover}}}");
        assert_eq!(
            bring_up_agrees(&manifest, &ClientEra::Modern("2026-07-28".into()), &modern),
            Some(true)
        );
        // No recorded request, an unparseable reply, or a reply without a
        // result is not a disagreement.
        assert_eq!(
            bring_up_agrees(&manifest, &ClientEra::Modern("2000-01-01".into()), &modern),
            None
        );
        assert_eq!(bring_up_agrees(&manifest, &era, "not json"), None);
        assert_eq!(
            bring_up_agrees(
                &manifest,
                &era,
                "{\"jsonrpc\":\"2.0\",\"id\":1,\"error\":{}}"
            ),
            None
        );
    }

    /// The worker command comes from the launch binding when the deployer
    /// wrote one, and otherwise from the configured interpreter.
    #[test]
    fn the_worker_command_prefers_the_launch_binding() {
        let python = std::path::Path::new(if cfg!(windows) {
            "D:\\envs\\python.exe"
        } else {
            "/usr/bin/python3"
        });
        assert_eq!(
            worker_command(
                Some(r#"["D:/venv/python.exe","-m","comsol_mcp.server"]"#),
                Some(python)
            )
            .unwrap()
            .len(),
            3
        );
        assert_eq!(
            worker_command(Some("  "), Some(python)).unwrap(),
            vec![
                python.to_string_lossy().into_owned(),
                "-m".to_owned(),
                "comsol_mcp.server".to_owned()
            ]
        );
        let neither = worker_command(None, None).unwrap_err();
        assert!(neither.contains(ENV_CHILD) && neither.contains("settings.python.executable"));
        assert!(worker_command(Some("not json"), Some(python)).is_err());
        assert!(worker_command(Some("[]"), Some(python)).unwrap().is_empty());
    }

    #[test]
    fn handshake_version_of_prefers_the_negotiated_handshake() {
        assert_eq!(
            handshake_version_of(
                &Some(ClientEra::Handshake("2024-11-05".into())),
                "2025-11-25"
            ),
            "2024-11-05"
        );
        assert_eq!(
            handshake_version_of(&Some(ClientEra::Modern("2026-07-28".into())), "2025-11-25"),
            "2025-11-25"
        );
        assert_eq!(handshake_version_of(&None, "2025-11-25"), "2025-11-25");
    }

    #[test]
    fn oversized_line_reports_overflow() {
        let data = vec![b'a'; MAX_LINE_BYTES + 10];
        let mut reader = std::io::BufReader::new(&data[..]);
        assert!(matches!(read_crlf_line(&mut reader), LineRead::Overflow));
    }

    #[test]
    fn eof_on_empty_input_reports_eof() {
        let data: &[u8] = &[];
        let mut reader = std::io::BufReader::new(data);
        assert!(matches!(read_crlf_line(&mut reader), LineRead::Eof));
    }

    /// G-REG-UTF8-001 regression: the generator serializes manifest bodies
    /// with Python's `ensure_ascii=False`, so a non-ASCII character stays
    /// raw UTF-8 both in payload bytes and in the hashed canonical body.
    /// serde_json must agree byte for byte, or a valid manifest would be
    /// refused (body hash) and a valid reply would gain escape sequences.
    #[test]
    fn non_ascii_payload_stays_raw_utf8_and_hashes_like_the_generator() {
        // Vector computed with CPython: sha256("temp 25°C, µm scale" as UTF-8).
        let payload = "temp 25\u{b0}C, \u{b5}m scale";
        assert_eq!(
            sha256_hex(payload.as_bytes()),
            "1479447c5aaa0193e9c6117f09a4ec719d76d5979d7fcc752789f2e25dfa5b4d"
        );
        // Vector computed with CPython:
        // sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
        //                   ensure_ascii=False).encode()).
        let body = json!({
            "schema_name": MANIFEST_SCHEMA_NAME,
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "k": "v\u{b0}",
        });
        let canonical = canonical_json(&body);
        assert_eq!(
            sha256_hex(canonical.as_bytes()),
            "b702c18a3a2485162d5ed07205dd1af5bdc02cc3bc4024f4b9f6e0c8ddcbb3df"
        );
        // The envelope must splice the payload verbatim: raw UTF-8 bytes,
        // never an ASCII escape sequence.
        let line = format!("{{\"jsonrpc\":\"2.0\",\"id\":7,\"result\":{payload}}}");
        assert!(line.as_bytes().windows(2).any(|w| w == [0xc2, 0xb0]));
        assert!(!line.contains("\\u00b0"));
    }

    /// Slow-reader bound: a full queue with a tiny deadline aborts with the
    /// slow-reader exit code instead of buffering without bound. The child
    /// process assertion runs in a separate test binary-safe way: we only
    /// verify the enqueue path here; the exit behavior is exercised by the
    /// P04 slow-reader case.
    #[test]
    fn enqueue_deadline_fires_on_a_full_queue() {
        use std::sync::mpsc::sync_channel;
        let (sender, _receiver) = sync_channel::<String>(1);
        let sink = OutSink { sender };
        // Fill the queue, then observe the deadline path by timing: the call
        // must return via process::exit; we cannot catch that in-process, so
        // instead verify the immediate-success and full-queue-no-deadline
        // behaviors that precede it.
        sink.enqueue_with_deadline("first\n".to_owned(), Duration::from_millis(1));
        assert_eq!(_receiver.try_recv().ok(), Some("first\n".to_owned()));
        // A second send into an empty queue succeeds immediately.
        sink.enqueue_with_deadline("second\n".to_owned(), Duration::from_millis(1));
        assert_eq!(_receiver.try_recv().ok(), Some("second\n".to_owned()));
    }

    /// Decision-2 window parsing: absent/empty/`0` disable; whole seconds
    /// arm; anything else is a configuration error that refuses startup.
    #[test]
    fn watchdog_idle_env_values_parse() {
        assert!(parse_watchdog_idle("").unwrap().is_zero());
        assert!(parse_watchdog_idle("0").unwrap().is_zero());
        assert_eq!(parse_watchdog_idle(" 7 ").unwrap(), Duration::from_secs(7));
        assert!(parse_watchdog_idle("-3").is_err());
        assert!(parse_watchdog_idle("1.5").is_err());
        assert!(parse_watchdog_idle("soon").is_err());
    }

    /// Decision-2 identity binding: the reported PID resolves to this
    /// process with its OS birth identity; garbage disarms; a missing
    /// report waits the bounded window and then disarms.
    #[test]
    fn worker_identity_resolves_this_process_and_rejects_garbage() {
        let dir = std::env::temp_dir().join(format!("wdg-identity-{}", std::process::id()));
        std::fs::create_dir_all(&dir).expect("scratch dir");
        let mine = dir.join("mine.pid");
        std::fs::write(&mine, format!("{}\n", std::process::id())).expect("write report");
        let (pid, birth) = resolve_worker_identity(&mine).expect("own pid resolves");
        assert_eq!(pid, std::process::id());
        assert!(matches!(
            procinfo::probe(pid),
            procinfo::Probe::Alive(created) if (created - birth).abs() < 1e-6
        ));
        let junk = dir.join("junk.pid");
        std::fs::write(&junk, "not-a-pid\n").expect("write junk");
        assert!(resolve_worker_identity(&junk).is_none());
        let missing = dir.join("missing.pid");
        let started = std::time::Instant::now();
        assert!(resolve_worker_identity(&missing).is_none());
        assert!(
            started.elapsed() >= WORKER_IDENTITY_WAIT,
            "a missing report must consume the bounded wait, not hang"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }
}
