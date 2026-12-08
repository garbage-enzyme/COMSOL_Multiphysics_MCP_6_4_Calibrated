//! G-EOF-01 controls: release only after verified worker/descendant cleanup.
//!
//! Harness-free so this same executable can play every fixture role the
//! shim spawns. The checks drive the real shim binary end to end (real
//! settings identity, real admission record, real containment):
//!
//! - `eof_with_live_worker_keeps_the_record`: pipe EOF with a still-alive
//!   worker keeps the record (the old defect released the record while the
//!   worker lived). The next start admits only after the worker is verifiably
//!   gone: on Windows the worker died with the shim's kill-on-close job, and
//!   the record verifies that (option A); on POSIX the worker is alive in the
//!   readable session, and the next start refuses until it exits.
//! - `reply_then_die_answers_exactly_once` (G-DUP-01): a worker reply is
//!   delivered exactly once; the crash close never answers the same id again.
//! - `worker_orphan_descendant_keeps_the_record`: an observed worker exit
//!   with a surviving descendant keeps the record (an observed exit alone
//!   proves nothing about deeper descendants).
//! - `verified_crash_releases_the_record`: observed death with an empty
//!   containment releases the record (the G3 regression).
//! - watchdog controls (decision 2, identity-bound after independent
//!   review): the launcher wedge (the reported interpreter dies while the
//!   launcher silently holds the pipe: no EOF, no data) closes exactly
//!   once via the watchdog on the interpreter's verified death; a NORMAL
//!   helper's exit during a healthy quiet call never fires; a worker that
//!   does not report its interpreter identity disarms the watchdog for the
//!   session instead of ever guessing; a healthy quiet call that outlives
//!   the window never fires; the watchdog is off unless
//!   `COMSOL_MCP_SHIM_WATCHDOG_IDLE` is set; and with the watchdog armed,
//!   a true EOF still owns the close (exit 3, one unknown answer).
//!
//! Launcher controls (0.8.3): the settings document selects the transport.
//! For `python` the launcher passes the streams and the exit code of the
//! Python server through and acquires nothing, and it refuses when the
//! document names no interpreter. For `shim` without a manifest in the
//! environment the launcher generates a discovery cache with the configured
//! interpreter, hits it on the next start, and regenerates it after the
//! settings change; it starts the worker under that interpreter when no
//! worker binding is set; and it drops a cache whose recorded bytes the
//! worker's own bring-up reply contradicts. An explicit manifest is never
//! written: a stale one is left as it is, and discovery comes from the
//! cache in the runtime directory or from the worker.
//!
//! Launch phase controls (0.8.3): a session records what it started. After
//! the client ends it hard, the next start recovers the record on its own,
//! for a session that only used discovery and for one that recorded a
//! worker (caller decision 2026-12-01, option A: the worker tree was in the
//! shim's kill-on-close job). A record without a phase keeps the operator
//! flow.
//!
//! Platform note: on Windows a dead host's registry job dies with its last
//! handle (WIN-CONTAIN-01), so a kept record stays operator-recoverable and
//! automatic recovery after host death is a POSIX-session property only;
//! the checks assert what each platform can prove.

use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use serde_json::{Value, json};

const SHIM: &str = env!("CARGO_BIN_EXE_comsol-mcp-shim");
const WORKER_EXIT_GRACE_SECS: u64 = 5;

fn main() {
    let arguments: Vec<String> = std::env::args().collect();
    if let Some(mode) = arguments
        .get(1)
        .and_then(|text| text.strip_prefix("--fixture="))
    {
        std::process::exit(fixture(mode, &arguments[2..]));
    }
    // The launcher controls start this executable as a stand-in interpreter
    // (`python.executable`). The shim then asks it for the Python server or
    // the manifest generator, exactly as it asks a real interpreter.
    if arguments.get(1).map(String::as_str) == Some("-m") {
        let code = match arguments.get(2).map(String::as_str) {
            Some("comsol_mcp.server") => stand_in_server(),
            Some("comsol_mcp.discovery_manifest") => stand_in_generator(&arguments[3..]),
            _ => 2,
        };
        std::process::exit(code);
    }
    type Check = fn() -> Result<(), String>;
    let checks: &[(&str, Check)] = &[
        (
            "eof_with_live_worker_keeps_the_record",
            eof_with_live_worker_keeps_the_record,
        ),
        (
            "reply_then_die_answers_exactly_once",
            reply_then_die_answers_exactly_once,
        ),
        (
            "python_transport_passes_streams_and_exit_code_through",
            python_transport_passes_streams_and_exit_code_through,
        ),
        (
            "python_transport_without_an_interpreter_refuses",
            python_transport_without_an_interpreter_refuses,
        ),
        (
            "shim_cache_is_generated_then_hit_then_regenerated",
            shim_cache_is_generated_then_hit_then_regenerated,
        ),
        (
            "shim_worker_defaults_to_the_configured_interpreter_and_agrees",
            shim_worker_defaults_to_the_configured_interpreter_and_agrees,
        ),
        (
            "a_disagreeing_manifest_is_dropped_for_the_rest_of_the_session",
            a_disagreeing_manifest_is_dropped_for_the_rest_of_the_session,
        ),
        (
            "a_stale_explicit_manifest_is_left_alone_and_the_cache_answers",
            a_stale_explicit_manifest_is_left_alone_and_the_cache_answers,
        ),
        (
            "a_stale_explicit_manifest_with_nothing_to_answer_refuses",
            a_stale_explicit_manifest_with_nothing_to_answer_refuses,
        ),
        (
            "a_legacy_client_with_a_stale_manifest_serves_through_its_worker",
            a_legacy_client_with_a_stale_manifest_serves_through_its_worker,
        ),
        (
            "watchdog_closes_when_the_reported_interpreter_dies",
            watchdog_closes_when_the_reported_interpreter_dies,
        ),
        (
            "watchdog_ignores_normal_helper_exit_during_a_call",
            watchdog_ignores_normal_helper_exit_during_a_call,
        ),
        (
            "watchdog_disarms_when_the_worker_does_not_report_identity",
            watchdog_disarms_when_the_worker_does_not_report_identity,
        ),
        (
            "non_native_runtime_is_refused_before_mutation",
            non_native_runtime_is_refused_before_mutation,
        ),
        (
            "watchdog_leaves_a_healthy_quiet_call_alone",
            watchdog_leaves_a_healthy_quiet_call_alone,
        ),
        (
            "watchdog_is_disabled_by_default",
            watchdog_is_disabled_by_default,
        ),
        (
            "watchdog_defers_to_the_eof_close",
            watchdog_defers_to_the_eof_close,
        ),
        (
            "worker_orphan_descendant_keeps_the_record",
            worker_orphan_descendant_keeps_the_record,
        ),
        (
            "verified_crash_releases_the_record",
            verified_crash_releases_the_record,
        ),
        (
            "a_discovery_only_session_is_recovered_after_a_hard_kill",
            a_discovery_only_session_is_recovered_after_a_hard_kill,
        ),
        (
            "a_worker_session_killed_hard_is_recovered_on_the_contract",
            a_worker_session_killed_hard_is_recovered_on_the_contract,
        ),
        (
            "a_record_without_a_phase_keeps_the_operator_flow",
            a_record_without_a_phase_keeps_the_operator_flow,
        ),
    ];
    let mut failed = 0;
    for (name, check) in checks {
        match check() {
            Ok(()) => println!("ok   {name}"),
            Err(problem) => {
                failed += 1;
                println!("FAIL {name}: {problem}");
            }
        }
    }
    std::process::exit(i32::from(failed != 0));
}

// ---------------------------------------------------------------------------
// Fixtures (spawned by the shim as its worker; the harness picks the mode
// per case through COMSOL_MCP_SHIM_CHILD, so every control drives exactly
// the worker behavior it needs)
// ---------------------------------------------------------------------------

/// One JSON-RPC reply for handshake and plain forwarded requests.
fn plain_reply(message: &Value) -> Value {
    json!({"jsonrpc": "2.0", "id": message["id"], "result": {"ok": true}})
}

fn send_reply(reply: &Value) {
    println!("{reply}");
    let _ = std::io::stdout().flush();
}

// The orphan descendant deliberately outlives its worker without a wait.
#[allow(clippy::zombie_processes)]
fn spawn_orphan(seconds: u64) -> u32 {
    let mut command = Command::new(std::env::current_exe().expect("own exe"));
    command
        .arg("--fixture=orphan")
        .arg(seconds.to_string())
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    command.spawn().expect("orphan spawns").id()
}

/// The half-open wedge descendant: unlike `spawn_orphan`, this one KEEPS
/// the worker's stdout write end open (stdout stays inherited). The worker
/// then exits without answering, so the shim sees neither EOF nor data —
/// the exact shape a venv launcher leaves when the underlying interpreter
/// dies mid-stream.
#[allow(clippy::zombie_processes)]
fn spawn_holder(seconds: u64) -> u32 {
    let mut command = Command::new(std::env::current_exe().expect("own exe"));
    command
        .arg("--fixture=holder")
        .arg(seconds.to_string())
        .stdin(Stdio::null());
    // stdout and stderr deliberately stay inherited: the holder must hold
    // the worker's stdout pipe open for the whole control.
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    command.spawn().expect("holder spawns").id()
}

/// Decision-2 identity contract: write THIS process's PID to the file the
/// shim named, the way the shipped Python worker does at startup.
fn write_identity_file() {
    if let Ok(path) = std::env::var("COMSOL_MCP_SHIM_WORKER_IDENTITY_FILE") {
        let _ = std::fs::write(&path, format!("{}\n", std::process::id()));
    }
}

fn report_identity_to(path: &str, pid: u32) {
    let _ = std::fs::write(path, format!("{pid}\n"));
}

/// Read stdin lines until EOF. `on_init` runs before the handshake reply
/// (identity/fixture setup); `on_call` reacts to one forwarded tools/call;
/// the reactive modes end the process inside it, the generic echo mode
/// returns and gets the plain reply.
fn worker_loop_with(mut on_init: impl FnMut(&Value), mut on_call: impl FnMut(&Value)) -> i32 {
    let stdin = std::io::stdin();
    for line in stdin.lock().lines() {
        let Ok(line) = line else { break };
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let Ok(message) = serde_json::from_str::<Value>(trimmed) else {
            continue;
        };
        let method = message.get("method").and_then(Value::as_str);
        if method.is_none() {
            continue; // Client responses are not answered here.
        }
        if method == Some("initialize") || method == Some("server/discover") {
            on_init(&message);
            send_reply(&plain_reply(&message));
            continue;
        }
        if method == Some("tools/call") {
            on_call(&message);
            send_reply(&plain_reply(&message));
        }
    }
    0
}

fn worker_loop(on_call: impl FnMut(&Value)) -> i32 {
    worker_loop_with(|_| {}, on_call)
}

/// The reporting variant every decision-2 fixture uses unless the control
/// specifically tests the non-reporting (disarmed) path.
fn reporting_worker_loop(on_call: impl FnMut(&Value)) -> i32 {
    write_identity_file();
    worker_loop_with(|_| {}, on_call)
}

fn close_stdout() {
    #[cfg(windows)]
    {
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn GetStdHandle(nstdhandle: i32) -> *mut core::ffi::c_void;
            fn CloseHandle(handle: *mut core::ffi::c_void) -> i32;
        }
        const STD_OUTPUT_HANDLE: i32 = -11;
        unsafe {
            let handle = GetStdHandle(STD_OUTPUT_HANDLE);
            if !handle.is_null() {
                CloseHandle(handle);
            }
        }
    }
    #[cfg(unix)]
    {
        use std::os::fd::FromRawFd;
        // Take ownership of fd 1 and drop it: a real pipe EOF.
        unsafe { drop(std::os::fd::OwnedFd::from_raw_fd(1)) };
    }
}

// The orphan descendant itself: sleep, then exit.
fn orphan_sleeper(arguments: &[String]) -> i32 {
    let seconds = arguments.first().and_then(|t| t.parse().ok()).unwrap_or(4);
    std::thread::sleep(Duration::from_secs(seconds));
    0
}

fn fixture(mode: &str, arguments: &[String]) -> i32 {
    match mode {
        // Closes its stdout on the first forwarded call, then stays alive.
        "alive-close-worker" => reporting_worker_loop(|_| {
            eprintln!("WORKER-PID {}", std::process::id());
            let _ = std::io::stdout().flush();
            close_stdout();
            std::thread::sleep(Duration::from_secs(10));
            std::process::exit(0);
        }),
        // Answers the forwarded call, leaves an orphan, then exits: EOF
        // with a surviving descendant.
        "orphan-worker" => reporting_worker_loop(|message| {
            let orphan = spawn_orphan(4);
            eprintln!("ORPHAN-PID {orphan}");
            let reply =
                json!({"jsonrpc": "2.0", "id": message["id"], "result": {"orphan": orphan}});
            send_reply(&reply);
            std::process::exit(0);
        }),
        // A plain crash: no reply, no descendant.
        "die-worker" => reporting_worker_loop(|_| {
            eprintln!("DYING");
            std::process::exit(0);
        }),
        // G-DUP-01: answers the forwarded call, then dies. The reply was
        // already delivered, so the crash close must not answer the same
        // id a second time.
        "reply-die-worker" => reporting_worker_loop(|message| {
            let reply =
                json!({"jsonrpc": "2.0", "id": message["id"], "result": {"answered": true}});
            send_reply(&reply);
            eprintln!("DYING");
            std::process::exit(0);
        }),
        // The generic echo worker for recovery and clean-close sessions.
        "echo" => reporting_worker_loop(|_| {}),
        // Decision-2 launcher wedge with a bound identity: this process is
        // the LAUNCHER. It reports the holder (the "interpreter") as the
        // session's executing interpreter, the holder keeps the worker's
        // stdout open and dies after two seconds, and the launcher lives
        // on silently with its own copy of the pipe — no EOF, no data.
        "wedge-launcher-worker" => {
            write_identity_file();
            worker_loop_with(
                |_| {
                    let holder = spawn_holder(2);
                    eprintln!("HOLDER-PID {holder}");
                    if let Ok(path) = std::env::var("COMSOL_MCP_SHIM_WORKER_IDENTITY_FILE") {
                        report_identity_to(&path, holder);
                    }
                },
                |_| {
                    std::thread::sleep(Duration::from_secs(30));
                },
            )
        }
        // The independent review's counterexample: a NORMAL helper (null
        // stdio, started before the handshake reply) exits on its own
        // while the worker serves a healthy slow call and then replies.
        "helper-turnover-worker" => {
            write_identity_file();
            worker_loop_with(
                |_| {
                    let helper = spawn_orphan(2);
                    eprintln!("HELPER-PID {helper}");
                },
                |_| {
                    std::thread::sleep(Duration::from_secs(4));
                },
            )
        }
        // The wedge shape WITHOUT an identity report: the worker exits
        // unanswered while a descendant holds its stdout. An unprotected
        // session must stay un-fired, never be closed on a guess. The
        // holder lives six seconds: past the disarm observation window,
        // short enough that POSIX's deliberate close (which waits for a
        // pipe-holding descendant) still finishes inside the control.
        "silent-holder-no-identity" => worker_loop(|_| {
            let holder = spawn_holder(6);
            eprintln!("HOLDER-PID {holder}");
            std::process::exit(0);
        }),
        // A healthy slow call: silent for seconds, then the plain reply.
        "quiet-worker" => reporting_worker_loop(|_| {
            std::thread::sleep(Duration::from_secs(3));
        }),
        // The orphan descendant itself (also the normal short-lived helper).
        "orphan" => orphan_sleeper(arguments),
        // The pipe-holding descendant: alive, silent, holding stdout.
        "holder" => orphan_sleeper(arguments),
        other => {
            eprintln!("unknown fixture mode: {other}");
            2
        }
    }
}

// ---------------------------------------------------------------------------
// Stand-in interpreter (the launcher controls set it as python.executable)
// ---------------------------------------------------------------------------

/// The `result` the stand-in server answers to `initialize`. The stand-in
/// generator records the same bytes, so the launcher's bring-up check agrees
/// unless a control changes one side on purpose.
const STAND_IN_INITIALIZE: &str = r#"{"protocolVersion":"2025-11-25","capabilities":{"tools":{"listChanged":false}},"serverInfo":{"name":"stand-in-server","version":"0.0.0"},"instructions":"stand-in server for the launcher controls"}"#;
const STAND_IN_TOOLS: &str = r#"{"tools":[{"name":"stand_in_tool","description":"stand-in tool","inputSchema":{"type":"object","properties":{}}}]}"#;

/// `python -m comsol_mcp.server`: answer each request, exit 0 on EOF. With
/// `STAND_IN_EXIT_CODE` set, exit with that code after the first answer.
fn stand_in_server() -> i32 {
    let stdin = std::io::stdin();
    let exit_code = std::env::var("STAND_IN_EXIT_CODE")
        .ok()
        .and_then(|text| text.parse::<i32>().ok());
    for line in stdin.lock().lines().map_while(Result::ok) {
        let Ok(message) = serde_json::from_str::<Value>(&line) else {
            continue;
        };
        let Some(id) = message.get("id") else {
            continue;
        };
        let result = if message.get("method").and_then(Value::as_str) == Some("initialize") {
            serde_json::from_str(STAND_IN_INITIALIZE).expect("stand-in initialize")
        } else {
            json!({"served_by": "worker"})
        };
        println!("{}", json!({"jsonrpc": "2.0", "id": id, "result": result}));
        let _ = std::io::stdout().flush();
        if let Some(code) = exit_code {
            return code;
        }
    }
    0
}

fn sha256_text(text: &str) -> String {
    use sha2::{Digest, Sha256};
    let digest = Sha256::digest(text.as_bytes());
    digest.iter().map(|b| format!("{b:02x}")).collect()
}

/// Compute the body hash the way the generator and the shim both do: the
/// sorted-key compact JSON of everything but `manifest_sha256`.
fn seal_manifest(mut manifest: Value) -> Value {
    let mut body = manifest.clone();
    body.as_object_mut()
        .expect("manifest object")
        .remove("manifest_sha256");
    manifest["manifest_sha256"] = json!(sha256_text(
        &serde_json::to_string(&body).expect("canonical body")
    ));
    manifest
}

/// One manifest bound to the settings the environment names.
fn stand_in_manifest() -> Value {
    let settings_path = std::env::var("COMSOL_MCP_SETTINGS_PATH").expect("settings path");
    let initialize = sha256_text(STAND_IN_INITIALIZE);
    let tools = sha256_text(STAND_IN_TOOLS);
    let ping = sha256_text("{}");
    seal_manifest(json!({
        "schema_name": "comsol_mcp.discovery_manifest",
        "schema_version": "1.0.0",
        "binding": {
            "settings": {
                "source": "environment",
                "path": settings_path,
                "sha256": sha256_file(Path::new(&settings_path)),
            },
            "package": {"package_version": env!("CARGO_PKG_VERSION")},
            "environment": {
                "COMSOL_MCP_SETTINGS_PATH": {"present": true, "value": settings_path},
            },
        },
        "selection": {"profile": "stand-in"},
        "wire": {"stdio_line_terminator": "\n", "encoding": "utf-8"},
        "negotiation": {
            "handshake_versions": ["2025-11-25"],
            "modern_versions": [],
            "unlisted_handshake_version_answers_as": "2025-11-25",
        },
        "responses": [
            {"era": "handshake", "protocol_version": "2025-11-25", "method": "initialize", "cursor": null, "result_sha256": initialize},
            {"era": "handshake", "protocol_version": "2025-11-25", "method": "tools/list", "cursor": null, "result_sha256": tools},
            {"era": "handshake", "protocol_version": "2025-11-25", "method": "ping", "cursor": null, "result_sha256": ping},
        ],
        "payloads": {initialize: STAND_IN_INITIALIZE, tools: STAND_IN_TOOLS, ping: "{}"},
    }))
}

/// `python -m comsol_mcp.discovery_manifest generate --output <path>`.
fn stand_in_generator(arguments: &[String]) -> i32 {
    let Some(position) = arguments.iter().position(|text| text == "--output") else {
        eprintln!("stand-in generator: no --output");
        return 2;
    };
    let Some(output) = arguments.get(position + 1) else {
        eprintln!("stand-in generator: --output has no path");
        return 2;
    };
    let manifest = stand_in_manifest();
    if let Some(directory) = Path::new(output).parent() {
        let _ = std::fs::create_dir_all(directory);
    }
    match std::fs::write(output, serde_json::to_string(&manifest).expect("manifest")) {
        Ok(()) => 0,
        Err(problem) => {
            eprintln!("stand-in generator: cannot write {output}: {problem}");
            2
        }
    }
}

/// Rewrite the cached manifest so that it is still consistent and bound to
/// this startup, but records other initialize bytes than the server answers.
fn tamper_cached_initialize(cache: &Path) {
    let mut manifest: Value =
        serde_json::from_slice(&std::fs::read(cache).expect("read cache")).expect("cache is JSON");
    let old = manifest["responses"]
        .as_array()
        .expect("responses")
        .iter()
        .find(|row| row["method"] == json!("initialize"))
        .expect("initialize row")["result_sha256"]
        .as_str()
        .expect("digest")
        .to_owned();
    let mut payload: Value = serde_json::from_str(STAND_IN_INITIALIZE).expect("payload");
    payload["serverInfo"]["name"] = json!("other-server");
    let text = serde_json::to_string(&payload).expect("payload text");
    let new = sha256_text(&text);
    let payloads = manifest["payloads"].as_object_mut().expect("payloads");
    payloads.remove(&old);
    payloads.insert(new.clone(), json!(text));
    let row = manifest["responses"]
        .as_array_mut()
        .expect("responses")
        .iter_mut()
        .find(|row| row["method"] == json!("initialize"))
        .expect("initialize row");
    row["result_sha256"] = json!(new);
    let manifest = seal_manifest(manifest);
    std::fs::write(cache, serde_json::to_string(&manifest).expect("manifest"))
        .expect("write cache");
}

// ---------------------------------------------------------------------------
// Harness
// ---------------------------------------------------------------------------

/// Spawn the shim for a launcher control: no worker binding and no manifest
/// in the environment (the caller adds what its case needs), the settings
/// document the caller built, and a trace file whose path is returned.
fn spawn_launcher(home: &Path, settings: &Value, extra: &[(&str, &str)]) -> (Session, PathBuf) {
    let path = home.join("settings.json");
    std::fs::write(&path, serde_json::to_string(settings).expect("settings"))
        .expect("write settings");
    let mut environment: Vec<(String, String)> = std::env::vars()
        .filter(|(key, _)| !key.starts_with("COMSOL_MCP_"))
        .collect();
    // One trace file per session: the shim appends to the file it is given.
    static SESSIONS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let trace = home.join(format!(
        "trace-{}.log",
        SESSIONS.fetch_add(1, std::sync::atomic::Ordering::SeqCst)
    ));
    environment.push((
        "COMSOL_MCP_SETTINGS_PATH".to_owned(),
        path.to_string_lossy().into_owned(),
    ));
    environment.push((
        "COMSOL_MCP_RUNTIME_DIR".to_owned(),
        home.join("runtime").to_string_lossy().into_owned(),
    ));
    environment.push((
        "COMSOL_MCP_SHIM_TRACE".to_owned(),
        trace.to_string_lossy().into_owned(),
    ));
    for (key, value) in extra {
        environment.push(((*key).to_owned(), (*value).to_owned()));
    }
    (spawn_with_environment(&environment), trace)
}

/// A settings document for the launcher controls. `python` is the stand-in
/// interpreter, or `None`.
fn launcher_settings(home: &Path, transport: &str, python: Option<&str>) -> Value {
    let runtime = home.join("runtime");
    json!({
        "schema_name": "comsol_mcp.settings",
        "schema_version": "1.5.0",
        "transport": transport,
        "shim_binary": {
            "path": SHIM,
            "sha256": sha256_file(Path::new(SHIM)),
            "version": env!("CARGO_PKG_VERSION"),
            "platform": env!("COMSOL_MCP_SHIM_TARGET"),
        },
        "runtime": {"directory": runtime.to_string_lossy()},
        "python": {"executable": python},
    })
}

fn stand_in_interpreter() -> String {
    std::env::current_exe()
        .expect("own exe")
        .to_string_lossy()
        .into_owned()
}

fn cache_path(home: &Path) -> PathBuf {
    home.join("runtime").join("shim-discovery.json")
}

/// The shim's stderr is drained live from session start: the fixture
/// worker inherits that pipe, so a post-exit drain would block until every
/// writer dies and skew the case timeline. Marker lines (WORKER-PID,
/// ORPHAN-PID, DYING) are recorded as they arrive.
struct Session {
    proc: Child,
    stdout: BufReader<std::process::ChildStdout>,
    markers: std::sync::Arc<std::sync::Mutex<Vec<(String, u32)>>>,
    stderr_text: std::sync::Arc<std::sync::Mutex<String>>,
}

fn sha256_file(path: &Path) -> String {
    let bytes = std::fs::read(path).expect("read file");
    use sha2::{Digest, Sha256};
    let digest = Sha256::digest(&bytes);
    digest.iter().map(|b| format!("{b:02x}")).collect()
}

fn case_dir(name: &str) -> PathBuf {
    let base = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join(format!(
        "geof-{}-{}",
        name,
        std::process::id()
    ));
    let runtime = base.join("runtime");
    std::fs::create_dir_all(&runtime).expect("runtime dir");
    base
}

fn write_settings(home: &Path) -> PathBuf {
    let runtime = home.join("runtime");
    let settings = json!({
        "schema_name": "comsol_mcp.settings",
        "schema_version": "1.4.0",
        "transport": "shim",
        "shim_binary": {
            "path": SHIM,
            "sha256": sha256_file(Path::new(SHIM)),
            "version": env!("CARGO_PKG_VERSION"),
            "platform": env!("COMSOL_MCP_SHIM_TARGET"),
        },
        "runtime": {"directory": runtime.to_string_lossy()},
    });
    let path = home.join("settings.json");
    std::fs::write(&path, serde_json::to_string(&settings).expect("settings"))
        .expect("write settings");
    path
}

fn spawn_shim(home: &Path, worker_mode: &str) -> Session {
    spawn_shim_with_env(home, worker_mode, &[])
}

fn spawn_shim_with_env(home: &Path, worker_mode: &str, extra: &[(&str, &str)]) -> Session {
    let settings = write_settings(home);
    let mut environment: Vec<(String, String)> = std::env::vars()
        .filter(|(key, _)| !key.starts_with("COMSOL_MCP_"))
        .collect();
    let child_spec = json!([
        std::env::current_exe().expect("own exe").to_string_lossy(),
        format!("--fixture={worker_mode}")
    ]);
    environment.push((
        "COMSOL_MCP_SETTINGS_PATH".to_owned(),
        settings.to_string_lossy().into_owned(),
    ));
    environment.push((
        "COMSOL_MCP_RUNTIME_DIR".to_owned(),
        home.join("runtime").to_string_lossy().into_owned(),
    ));
    environment.push((
        "COMSOL_MCP_SHIM_CHILD".to_owned(),
        serde_json::to_string(&child_spec).expect("child spec"),
    ));
    for (key, value) in extra {
        environment.push(((*key).to_owned(), (*value).to_owned()));
    }
    spawn_with_environment(&environment)
}

fn spawn_with_environment(environment: &[(String, String)]) -> Session {
    let mut command = Command::new(SHIM);
    command
        .env_clear()
        .envs(environment.iter().cloned())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    let mut proc = command.spawn().expect("shim spawns");
    let stdout = BufReader::new(proc.stdout.take().expect("shim stdout"));
    let markers: std::sync::Arc<std::sync::Mutex<Vec<(String, u32)>>> =
        std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
    let stderr_text: std::sync::Arc<std::sync::Mutex<String>> =
        std::sync::Arc::new(std::sync::Mutex::new(String::new()));
    if let Some(pipe) = proc.stderr.take() {
        let sink_markers = std::sync::Arc::clone(&markers);
        let sink_text = std::sync::Arc::clone(&stderr_text);
        std::thread::spawn(move || {
            let reader = BufReader::new(pipe);
            for line in reader.lines().map_while(Result::ok) {
                if let Some((name, pid)) = marker_of(&line) {
                    sink_markers.lock().unwrap().push((name, pid));
                }
                let mut text = sink_text.lock().unwrap();
                text.push_str(&line);
                text.push('\n');
            }
        });
    }
    Session {
        proc,
        stdout,
        markers,
        stderr_text,
    }
}

/// ``WORKER-PID 123`` / ``ORPHAN-PID 456`` -> (name, pid).
fn marker_of(line: &str) -> Option<(String, u32)> {
    let (name, rest) = line.split_once(' ')?;
    if !name.ends_with("-PID") {
        return None;
    }
    Some((
        name.trim_end_matches("-PID").to_owned(),
        rest.trim().parse().ok()?,
    ))
}

impl Session {
    /// Best effort: a refusing shim may already be gone by the time a
    /// probe writes; the exit code and stderr carry the assertion.
    fn send(&mut self, payload: &Value) {
        if let Some(stdin) = self.proc.stdin.as_mut() {
            let _ = stdin.write_all(format!("{}\n", payload).as_bytes());
            let _ = stdin.flush();
        }
    }

    fn read(&mut self) -> Value {
        let mut line = String::new();
        self.stdout.read_line(&mut line).expect("read from shim");
        serde_json::from_str(line.trim()).expect("shim reply is JSON")
    }

    /// Wait for the shim's OWN close decision with the client still
    /// connected: stdin stays open, so the deliberate-shutdown path cannot
    /// race the reader's EOF verification (the G-EOF-01 controls observe
    /// the EOF decision, not a teardown the harness triggered).
    fn wait_exit(&mut self, timeout: Duration) -> (i32, String) {
        let code = self.wait_for_exit_code(timeout);
        (code, self.stderr_snapshot())
    }

    /// Wait for exit after closing the client transport (the ordinary
    /// clean-close flow).
    fn finish(&mut self, timeout: Duration) -> (i32, String) {
        self.proc.stdin = None;
        let code = self.wait_for_exit_code(timeout);
        (code, self.stderr_snapshot())
    }

    /// Wait for a fixture marker to appear on stderr.
    fn wait_marker(&self, name: &str, timeout: Duration) -> Option<u32> {
        let deadline = Instant::now() + timeout;
        loop {
            if let Some(pid) = self.marker_pid(name) {
                return Some(pid);
            }
            if Instant::now() >= deadline {
                return None;
            }
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn marker_pid(&self, name: &str) -> Option<u32> {
        self.markers
            .lock()
            .unwrap()
            .iter()
            .find(|(marker, _)| marker == name)
            .map(|(_, pid)| *pid)
    }

    /// A short settle lets the live drain thread consume what the exiting
    /// process already wrote; it never waits for inherited writers.
    fn stderr_snapshot(&self) -> String {
        std::thread::sleep(Duration::from_millis(150));
        self.stderr_text.lock().unwrap().clone()
    }

    fn wait_for_exit_code(&mut self, timeout: Duration) -> i32 {
        let deadline = Instant::now() + timeout;
        loop {
            match self.proc.try_wait() {
                Ok(Some(status)) => return status.code().unwrap_or(-1),
                Err(_) => {
                    let _ = self.proc.kill();
                    let _ = self.proc.wait();
                    return -1;
                }
                Ok(None) if Instant::now() < deadline => {
                    std::thread::sleep(Duration::from_millis(50));
                }
                Ok(None) => {
                    let _ = self.proc.kill();
                    let _ = self.proc.wait();
                    return -1;
                }
            }
        }
    }
}

fn initialize(session: &mut Session, id: i64) -> Value {
    session.send(&json!({
        "jsonrpc": "2.0", "id": id, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                   "clientInfo": {"name": "geof", "version": "0"}}
    }));
    session.read()
}

fn lock_path(home: &Path) -> PathBuf {
    home.join("runtime").join("host_admission.lock")
}

fn pid_alive(pid: u32) -> bool {
    #[cfg(unix)]
    {
        Path::new(&format!("/proc/{pid}")).exists()
    }
    #[cfg(windows)]
    {
        // No liveness claim on Windows: the kill-on-close job makes the
        // worker tree die with the shim, so absence is expected there.
        let _ = pid;
        false
    }
}

/// True when the PID has EXITED: gone from /proc, or a not-yet-reaped
/// zombie (an exited process whose parent has not waited on it — the
/// normal helper's parent sleeps through the call, so the slot lingers).
fn pid_exited(pid: u32) -> bool {
    #[cfg(unix)]
    {
        match std::fs::read_to_string(format!("/proc/{pid}/stat")) {
            Err(_) => true,
            Ok(stat) => stat
                .rsplit(')')
                .next()
                .and_then(|tail| tail.split_whitespace().next())
                .is_some_and(|state| state == "Z"),
        }
    }
    #[cfg(windows)]
    {
        let _ = pid;
        true
    }
}

fn wait_pid_gone(pid: u32, timeout: Duration) {
    let deadline = Instant::now() + timeout;
    while Instant::now() < deadline {
        if !pid_alive(pid) {
            return;
        }
        std::thread::sleep(Duration::from_millis(100));
    }
}

// ---------------------------------------------------------------------------
// Controls
// ---------------------------------------------------------------------------

/// Live-worker EOF control (the reviewer's fixture, automated): the worker
/// closes its stdout and stays alive. The shim must answer the pending
/// request with an unknown result, keep the admission record, and refuse a
/// second session while the record's cleanup is unverified.
fn eof_with_live_worker_keeps_the_record() -> Result<(), String> {
    let home = case_dir("eof-live");
    let mut first = spawn_shim(&home, "alive-close-worker");
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let pending = first.read();
    let message = pending
        .pointer("/error/message")
        .and_then(Value::as_str)
        .unwrap_or_default();
    if pending.get("id") != Some(&json!(2)) || !message.contains("unknown") {
        return Err(format!(
            "pending request was not answered unknown: {pending}"
        ));
    }
    // The client stays connected: the shim's own EOF decision must keep
    // the record while the worker lives.
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    if code != 3 {
        return Err(format!("expected crash exit 3, got {code}: {stderr}"));
    }
    if !lock_path(&home).exists() {
        return Err("the record was released while the worker was still alive".into());
    }
    let worker_pid = first
        .wait_marker("WORKER", Duration::from_secs(10))
        .ok_or("the fixture worker pid was not observed")?;
    if cfg!(unix) && !pid_alive(worker_pid) {
        return Err("control premise broken: the worker died early".into());
    }
    // A second session must NOT initialize while the worker is alive. On
    // Windows the worker died with the shim's kill-on-close job when the
    // shim exited, so the next start verifies the cleanup from the record
    // (caller decision 2026-12-01, option A) and recovers it. On POSIX the
    // worker is alive in the readable session, and the next start refuses.
    let mut second = spawn_shim(&home, "echo");
    second.send(&json!({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}}
    }));
    if cfg!(windows) {
        let hello = second.read();
        if hello.get("id") != Some(&json!(1)) {
            return Err(format!(
                "the next start did not recover the record: {hello}"
            ));
        }
        let cleanup = &live_record(&home)["recovered_from"]["cleanup"];
        let verified = cleanup["launch_phase"] == json!("worker")
            && cleanup["basis"] == json!("launch_phase_contract")
            && cleanup["owned_processes"][0]["state"] == json!("stale");
        if !verified {
            return Err(format!(
                "the recovery did not verify the worker dead from the record: {cleanup}"
            ));
        }
        let (second_code, second_stderr) = second.finish(Duration::from_secs(20));
        if second_code != 0 {
            return Err(format!(
                "recovered session exit {second_code}: {second_stderr}"
            ));
        }
        if lock_path(&home).exists() {
            return Err("the recovered session did not release its record".into());
        }
        return Ok(());
    }
    let (second_code, second_stderr) = second.finish(Duration::from_secs(20));
    if second_code == 0 {
        return Err("a second session started while the worker was alive".into());
    }
    if !second_stderr.contains("refusing to start") {
        return Err(format!("second session did not refuse: {second_stderr}"));
    }
    if !lock_path(&home).exists() {
        return Err("the refusing session removed the kept record".into());
    }
    // Once the worker exits by itself, the stale record verifies clean and
    // a fresh session recovers automatically.
    wait_pid_gone(worker_pid, Duration::from_secs(20));
    let mut third = spawn_shim(&home, "echo");
    let hello = initialize(&mut third, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("recovery session failed: {hello}"));
    }
    let (third_code, third_stderr) = third.finish(Duration::from_secs(20));
    if third_code != 0 {
        return Err(format!(
            "recovery session exit {third_code}: {third_stderr}"
        ));
    }
    if lock_path(&home).exists() {
        return Err("the recovered session did not release its record".into());
    }
    Ok(())
}

/// G-DUP-01 control: the worker answers the pending request and then
/// dies. The client must receive EXACTLY ONE response for that id (the
/// reply); the crash close must not send a second unknown-result answer
/// for the already-answered id. The record is released after the
/// verified-clean crash (worker dead, no descendants).
fn reply_then_die_answers_exactly_once() -> Result<(), String> {
    let home = case_dir("reply-die");
    let mut first = spawn_shim(&home, "reply-die-worker");
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let reply = first.read();
    if reply.get("id") != Some(&json!(2)) || reply.pointer("/result/answered") != Some(&json!(true))
    {
        return Err(format!("the worker reply did not arrive: {reply}"));
    }
    // The client stays connected while the shim makes its own close
    // decision. Read everything the shim still sends until its stdout
    // closes: a duplicate answer for id 2 would appear here.
    let mut tail = Vec::new();
    let mut buffer = [0u8; 4096];
    let deadline = Instant::now() + Duration::from_secs(30);
    loop {
        let empty = first
            .stdout
            .fill_buf()
            .map(|slice| slice.is_empty())
            .unwrap_or(true);
        if empty || Instant::now() > deadline {
            break;
        }
        let read = std::io::Read::read(&mut first.stdout, &mut buffer).unwrap_or(0);
        if read == 0 {
            break;
        }
        tail.extend_from_slice(&buffer[..read]);
    }
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    let tail_text = String::from_utf8_lossy(&tail).into_owned();
    if code != 3 {
        return Err(format!("expected crash exit 3, got {code}: {stderr}"));
    }
    if !tail_text.trim().is_empty() {
        return Err(format!(
            "unexpected extra output after the reply: {tail_text}"
        ));
    }
    if lock_path(&home).exists() {
        return Err("a verified-clean reply-then-die crash kept the record".into());
    }
    Ok(())
}

/// Orphan-descendant control: the worker exits (stdout closes with its
/// death), but it leaves a descendant running. The observed exit alone must
/// not release the record.
fn worker_orphan_descendant_keeps_the_record() -> Result<(), String> {
    let home = case_dir("orphan");
    let mut first = spawn_shim(&home, "orphan-worker");
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let reply = first.read();
    if reply.get("id") != Some(&json!(2)) {
        return Err(format!("orphan fixture did not answer: {reply}"));
    }
    // The client stays connected: the observed exit plus a surviving
    // descendant must keep the record.
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    if code != 3 {
        return Err(format!("expected crash exit 3, got {code}: {stderr}"));
    }
    if !lock_path(&home).exists() {
        return Err("the record was released while a descendant was still running".into());
    }
    let orphan_pid = first
        .wait_marker("ORPHAN", Duration::from_secs(10))
        .ok_or("the orphan pid was not observed")?;
    if cfg!(unix) && !pid_alive(orphan_pid) {
        return Err("control premise broken: the orphan died before the check".into());
    }
    // POSIX: recovery stays refused while the orphan lives, then succeeds
    // after it exits by itself.
    if cfg!(unix) {
        let mut blocked = spawn_shim(&home, "echo");
        blocked.send(&json!({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "capabilities": {}}
        }));
        let (blocked_code, blocked_stderr) = blocked.finish(Duration::from_secs(20));
        if blocked_code == 0 {
            return Err("a session started while the orphan descendant lived".into());
        }
        if !blocked_stderr.contains("still running") {
            return Err(format!(
                "refusal did not name the descendant: {blocked_stderr}"
            ));
        }
        wait_pid_gone(orphan_pid, Duration::from_secs(20));
        let mut third = spawn_shim(&home, "echo");
        let hello = initialize(&mut third, 1);
        if hello.get("id") != Some(&json!(1)) {
            return Err(format!("recovery session failed: {hello}"));
        }
        let (third_code, third_stderr) = third.finish(Duration::from_secs(20));
        if third_code != 0 {
            return Err(format!(
                "recovery session exit {third_code}: {third_stderr}"
            ));
        }
        if lock_path(&home).exists() {
            return Err("the recovered session did not release its record".into());
        }
    }
    Ok(())
}

/// Verified-crash control (G3 regression): the worker dies with no
/// descendants. The record IS released, so the domain is immediately
/// reusable.
fn verified_crash_releases_the_record() -> Result<(), String> {
    let home = case_dir("crash");
    let mut first = spawn_shim(&home, "die-worker");
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let pending = first.read();
    let message = pending
        .pointer("/error/message")
        .and_then(Value::as_str)
        .unwrap_or_default();
    if pending.get("id") != Some(&json!(2)) || !message.contains("unknown") {
        return Err(format!(
            "pending request was not answered unknown: {pending}"
        ));
    }
    // The client stays connected: the crash close itself must release.
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    if code != 3 {
        return Err(format!("expected crash exit 3, got {code}: {stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("a verified-clean crash kept the record".into());
    }
    let mut second = spawn_shim(&home, "echo");
    let hello = initialize(&mut second, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!(
            "next session failed on the released domain: {hello}"
        ));
    }
    let (second_code, second_stderr) = second.finish(Duration::from_secs(20));
    if second_code != 0 {
        return Err(format!("next session exit {second_code}: {second_stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("the closing session did not release its record".into());
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// Watchdog controls (decision 2, identity-bound)
// ---------------------------------------------------------------------------

/// Decision-2 launcher wedge control: the worker (the launcher) reports
/// the holder as its executing interpreter; the holder keeps the worker's
/// stdout open and dies two seconds in, while the launcher lives on
/// silently holding its own copy of the pipe — no EOF, no data, no queue
/// pressure. With the window elapsed AND the reported interpreter
/// verifiably gone, the shim must answer the pending request exactly once
/// (a watchdog unknown), close with exit 5, and keep the record: the
/// surviving launcher makes cleanup unverified, like any unproven close.
fn watchdog_closes_when_the_reported_interpreter_dies() -> Result<(), String> {
    let home = case_dir("wdg-wedge");
    let mut first = spawn_shim_with_env(
        &home,
        "wedge-launcher-worker",
        &[("COMSOL_MCP_SHIM_WATCHDOG_IDLE", "1")],
    );
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    let started = Instant::now();
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let answer = first.read();
    let message = answer
        .pointer("/error/message")
        .and_then(Value::as_str)
        .unwrap_or_default();
    if answer.get("id") != Some(&json!(2)) || !message.contains("watchdog") {
        return Err(format!("the watchdog answer did not arrive: {answer}"));
    }
    // The interpreter lives ~2 s: a close before its death would mean the
    // watchdog fired on silence alone, not on the bound identity's exit.
    if started.elapsed() < Duration::from_millis(1500) {
        return Err(format!(
            "the watchdog fired before the reported interpreter died ({:?})",
            started.elapsed()
        ));
    }
    // Exactly one answer (G-DUP-01 discipline): the next read must be the
    // transport close, not a second response for the same id.
    let mut extra = String::new();
    let read = first.stdout.read_line(&mut extra).unwrap_or(0);
    if read > 0 && !extra.trim().is_empty() {
        return Err(format!(
            "unexpected output after the watchdog answer: {extra}"
        ));
    }
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    if code != 5 {
        return Err(format!("expected watchdog exit 5, got {code}: {stderr}"));
    }
    if !stderr.contains("watchdog armed") || !stderr.contains("verifiably gone") {
        return Err(format!(
            "the close was not attributed to the bound interpreter: {stderr}"
        ));
    }
    if !lock_path(&home).exists() {
        return Err("the watchdog released the record while the launcher lived".into());
    }
    let _holder = first
        .wait_marker("HOLDER", Duration::from_secs(10))
        .ok_or("the holder pid was not observed")?;
    Ok(())
}

/// The independent review's counterexample, now a regression control: a
/// NORMAL helper started before the handshake reply exits on its own while
/// the worker serves a healthy slow call. With the watchdog armed on the
/// worker's reported interpreter (which keeps running), the helper's exit
/// must not matter: the reply arrives intact and the session closes
/// cleanly with the record released.
fn watchdog_ignores_normal_helper_exit_during_a_call() -> Result<(), String> {
    let home = case_dir("wdg-helper");
    let mut session = spawn_shim_with_env(
        &home,
        "helper-turnover-worker",
        &[("COMSOL_MCP_SHIM_WATCHDOG_IDLE", "1")],
    );
    let hello = initialize(&mut session, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    let started = Instant::now();
    session.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let reply = session.read();
    if reply.get("id") != Some(&json!(2))
        || reply.get("error").is_some()
        || reply.pointer("/result/ok") != Some(&json!(true))
    {
        return Err(format!(
            "a normal helper exit closed a healthy call: {reply}"
        ));
    }
    if started.elapsed() < Duration::from_secs(4) {
        return Err(format!(
            "control premise broken: the reply came before the helper turnover ({:?})",
            started.elapsed()
        ));
    }
    let helper = session
        .wait_marker("HELPER", Duration::from_secs(10))
        .ok_or("the helper pid was not observed")?;
    if cfg!(unix) && !pid_exited(helper) {
        return Err("control premise broken: the helper outlived the call".into());
    }
    let (code, stderr) = session.finish(Duration::from_secs(20));
    if code != 0 {
        return Err(format!("expected clean close 0, got {code}: {stderr}"));
    }
    if !stderr.contains("watchdog armed") || stderr.contains("watchdog closing") {
        return Err(format!(
            "the watchdog was not armed-and-silent through the helper exit: {stderr}"
        ));
    }
    if lock_path(&home).exists() {
        return Err("the clean close kept the record".into());
    }
    Ok(())
}

/// Identity-ambiguity control: the wedge shape (worker exits unanswered, a
/// descendant holds its stdout) from a worker that does NOT report its
/// interpreter identity. The watchdog must disarm for the session rather
/// than guess which process matters: no close for three seconds past a
/// one-second window, a disarm attribution line, and the ordinary
/// deliberate close afterwards (record kept: the holder still runs).
fn watchdog_disarms_when_the_worker_does_not_report_identity() -> Result<(), String> {
    let home = case_dir("wdg-noid");
    let mut session = spawn_shim_with_env(
        &home,
        "silent-holder-no-identity",
        &[("COMSOL_MCP_SHIM_WATCHDOG_IDLE", "1")],
    );
    let hello = initialize(&mut session, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    session.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    // Every answer on this path accompanies a transport close, so a shim
    // that is still running three seconds in has neither answered nor
    // closed on a guess.
    let deadline = Instant::now() + Duration::from_secs(3);
    while Instant::now() < deadline {
        if let Ok(Some(status)) = session.proc.try_wait() {
            return Err(format!(
                "an unprotected session was closed anyway (exit {:?}): {}",
                status.code(),
                session.stderr_snapshot()
            ));
        }
        std::thread::sleep(Duration::from_millis(100));
    }
    let (code, stderr) = session.finish(Duration::from_secs(20));
    if !stderr.contains("did not report its interpreter identity") {
        return Err(format!("the disarm was not attributed: {stderr}"));
    }
    if stderr.contains("watchdog armed") || stderr.contains("watchdog closing") {
        return Err(format!("the watchdog acted without an identity: {stderr}"));
    }
    // The deliberate close is platform-specific in TIMING but converges:
    // Windows closes the kill-on-close job with the session (the holder
    // dies immediately); POSIX waits for the pipe-holding descendant (the
    // six-second holder) because the reader cannot see EOF before it. In
    // both cases the exit is 0 and the verified-clean record is released.
    if code != 0 {
        return Err(format!("expected deliberate close 0, got {code}: {stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("the deliberate close kept the record after the holder died".into());
    }
    Ok(())
}

/// Decision-2 healthy-call control: the worker stays silent well past the
/// armed window while its reported interpreter keeps running. The watchdog
/// must NOT fire — the reply arrives intact after the silent stretch, and
/// the session closes cleanly.
fn watchdog_leaves_a_healthy_quiet_call_alone() -> Result<(), String> {
    let home = case_dir("wdg-healthy");
    let mut session = spawn_shim_with_env(
        &home,
        "quiet-worker",
        &[("COMSOL_MCP_SHIM_WATCHDOG_IDLE", "1")],
    );
    let hello = initialize(&mut session, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    let started = Instant::now();
    session.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let reply = session.read();
    if reply.get("id") != Some(&json!(2))
        || reply.get("error").is_some()
        || reply.pointer("/result/ok") != Some(&json!(true))
    {
        return Err(format!(
            "the quiet worker's reply was not delivered intact: {reply}"
        ));
    }
    if started.elapsed() < Duration::from_secs(3) {
        return Err(format!(
            "control premise broken: the reply came before the quiet stretch ({:?})",
            started.elapsed()
        ));
    }
    let (code, stderr) = session.finish(Duration::from_secs(20));
    if code != 0 {
        return Err(format!("expected clean close 0, got {code}: {stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("the clean close kept the record".into());
    }
    Ok(())
}

/// Default-off control: the same silent stretch with the watchdog env
/// absent never closes early. The window only exists when configured.
fn watchdog_is_disabled_by_default() -> Result<(), String> {
    let home = case_dir("wdg-off");
    let mut session = spawn_shim(&home, "quiet-worker");
    let hello = initialize(&mut session, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    session.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let reply = session.read();
    if reply.get("id") != Some(&json!(2)) || reply.get("error").is_some() {
        return Err(format!(
            "the quiet worker's reply was not delivered intact: {reply}"
        ));
    }
    let (code, stderr) = session.finish(Duration::from_secs(20));
    if code != 0 {
        return Err(format!("expected clean close 0, got {code}: {stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("the clean close kept the record".into());
    }
    Ok(())
}

/// EOF-precedence control with the watchdog armed: when the worker's stdout
/// truly closes, the EOF close owns the outcome — exit 3, one unknown
/// answer, record released, domain reusable — and the armed watchdog
/// neither converts nor duplicates it.
fn watchdog_defers_to_the_eof_close() -> Result<(), String> {
    let home = case_dir("wdg-eof");
    let mut first = spawn_shim_with_env(
        &home,
        "die-worker",
        &[("COMSOL_MCP_SHIM_WATCHDOG_IDLE", "1")],
    );
    let hello = initialize(&mut first, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!("worker bring-up failed: {hello}"));
    }
    first.send(&json!({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "anything", "arguments": {}}
    }));
    let pending = first.read();
    let message = pending
        .pointer("/error/message")
        .and_then(Value::as_str)
        .unwrap_or_default();
    if pending.get("id") != Some(&json!(2))
        || !message.contains("worker exited")
        || message.contains("watchdog")
    {
        return Err(format!("the EOF close did not own the answer: {pending}"));
    }
    let mut extra = String::new();
    let read = first.stdout.read_line(&mut extra).unwrap_or(0);
    if read > 0 && !extra.trim().is_empty() {
        return Err(format!(
            "unexpected output after the unknown answer: {extra}"
        ));
    }
    let (code, stderr) = first.wait_exit(Duration::from_secs(WORKER_EXIT_GRACE_SECS + 25));
    if code != 3 {
        return Err(format!("expected crash exit 3, got {code}: {stderr}"));
    }
    if lock_path(&home).exists() {
        return Err("a verified-clean crash kept the record".into());
    }
    let mut second = spawn_shim(&home, "echo");
    let hello = initialize(&mut second, 1);
    if hello.get("id") != Some(&json!(1)) {
        return Err(format!(
            "next session failed on the released domain: {hello}"
        ));
    }
    let (second_code, second_stderr) = second.finish(Duration::from_secs(20));
    if second_code != 0 {
        return Err(format!("next session exit {second_code}: {second_stderr}"));
    }
    Ok(())
}

/// Caller decision 2026-11-15: runtime state on a non-native filesystem is
/// refused BEFORE any mutation. On a WSL 9p mount the shim must exit 2
/// with the actionable support refusal, must NOT create the runtime
/// directory at all, and must spawn no worker. POSIX-only control (the
/// check is a no-op on Windows by design); vacuous where no 9p mount
/// exists.
fn non_native_runtime_is_refused_before_mutation() -> Result<(), String> {
    if cfg!(windows) {
        return Ok(());
    }
    let probe = Path::new("/mnt/d");
    let mounts = std::fs::read_to_string("/proc/self/mounts").unwrap_or_default();
    if std::fs::canonicalize(probe).is_err() || !mounts.contains(" 9p ") {
        return Ok(()); // no WSL 9p mount on this host
    }
    let home = case_dir("fs-boundary");
    let runtime = probe.join(format!("comsol-mcp-fs-boundary-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&runtime);
    let settings = json!({
        "schema_name": "comsol_mcp.settings",
        "schema_version": "1.4.0",
        "transport": "shim",
        "shim_binary": {
            "path": SHIM,
            "sha256": sha256_file(Path::new(SHIM)),
            "version": env!("CARGO_PKG_VERSION"),
            "platform": env!("COMSOL_MCP_SHIM_TARGET"),
        },
        "runtime": {"directory": runtime.to_string_lossy()},
    });
    let settings_path = home.join("settings-9p.json");
    std::fs::write(
        &settings_path,
        serde_json::to_string(&settings).expect("settings"),
    )
    .expect("write settings");
    let child_spec = json!([
        std::env::current_exe().expect("own exe").to_string_lossy(),
        "--fixture=echo"
    ]);
    let mut command = Command::new(SHIM);
    command
        .env_clear()
        .env("COMSOL_MCP_SETTINGS_PATH", &settings_path)
        .env("COMSOL_MCP_RUNTIME_DIR", &runtime)
        .env(
            "COMSOL_MCP_SHIM_CHILD",
            serde_json::to_string(&child_spec).expect("spec"),
        )
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    let mut proc = command.spawn().expect("shim spawns");
    proc.stdin
        .as_mut()
        .expect("stdin")
        .write_all(b"{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{}}\n")
        .expect("write initialize");
    let output = proc.wait_with_output().expect("shim exits");
    let stderr = String::from_utf8_lossy(&output.stderr).into_owned();
    if !output.status.code().is_some_and(|code| code == 2) {
        return Err(format!(
            "expected refusal exit 2 on a 9p runtime, got {:?}: {stderr}",
            output.status.code()
        ));
    }
    if !stderr.contains("verified native lane") {
        return Err(format!(
            "the refusal was not the support boundary: {stderr}"
        ));
    }
    if runtime.exists() {
        return Err(format!(
            "the refusal mutated the unsupported runtime directory {}",
            runtime.display()
        ));
    }
    if !output.stdout.is_empty() {
        return Err(format!(
            "the refusing shim answered before refusing: {:?}",
            output.stdout
        ));
    }
    Ok(())
}

// ---------------------------------------------------------------------------
// Launcher controls (0.8.3: one entry point, the settings select the
// transport, and the launcher maintains the discovery manifest)
// ---------------------------------------------------------------------------

/// Read what a session traced, as `(event, facts)` pairs.
fn trace_events(trace: &Path) -> Vec<(String, String)> {
    std::fs::read_to_string(trace)
        .expect("trace file")
        .lines()
        .filter_map(|line| {
            let mut parts = line.splitn(4, ' ');
            let _millis = parts.next()?;
            let _pid = parts.next()?;
            Some((
                parts.next()?.to_owned(),
                parts.next().unwrap_or("").to_owned(),
            ))
        })
        .collect()
}

fn expect(condition: bool, problem: &str) -> Result<(), String> {
    if condition {
        Ok(())
    } else {
        Err(problem.to_owned())
    }
}

fn stand_in_initialize_result() -> Value {
    serde_json::from_str(STAND_IN_INITIALIZE).expect("stand-in initialize")
}

fn call_stand_in_tool(session: &mut Session, id: i64) -> Value {
    session.send(&json!({
        "jsonrpc": "2.0", "id": id, "method": "tools/call",
        "params": {"name": "stand_in_tool", "arguments": {}}
    }));
    session.read()
}

/// Transport "python": the launcher is transparent. The server's replies and
/// exit code come back unchanged, and the launcher acquires nothing.
fn python_transport_passes_streams_and_exit_code_through() -> Result<(), String> {
    let home = case_dir("python-launch");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "python", Some(&python));
    let (mut session, trace) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut session, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("the server's initialize did not come through: {reply}"),
    )?;
    session.send(&json!({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}));
    let reply = session.read();
    expect(
        reply["result"]["served_by"] == json!("worker"),
        &format!("the server's tools/list did not come through: {reply}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(
        code == 0,
        &format!("expected the server's exit code 0, got {code}: {stderr}"),
    )?;
    let events: Vec<String> = trace_events(&trace)
        .into_iter()
        .map(|(event, _)| event)
        .collect();
    expect(
        events.contains(&"python_launch".to_owned()) && events.contains(&"python_exit".to_owned()),
        &format!("the launcher did not record the Python start and exit: {events:?}"),
    )?;
    expect(
        !events.iter().any(|event| {
            [
                "admission_acquired",
                "worker_spawned",
                "manifest_cache",
                "refused",
            ]
            .contains(&event.as_str())
        }),
        &format!("the launcher ran a shim path for transport python: {events:?}"),
    )?;
    expect(
        !lock_path(&home).exists(),
        "the launcher left an admission record for transport python",
    )?;

    // The server's own exit code is the launcher's.
    let (mut session, _) = spawn_launcher(&home, &settings, &[("STAND_IN_EXIT_CODE", "7")]);
    let reply = initialize(&mut session, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("the server's initialize did not come through: {reply}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(
        code == 7,
        &format!("expected the server's exit code 7, got {code}: {stderr}"),
    )
}

fn python_transport_without_an_interpreter_refuses() -> Result<(), String> {
    let home = case_dir("python-missing");
    let settings = launcher_settings(&home, "python", None);
    let (mut session, _) = spawn_launcher(&home, &settings, &[]);
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(
        code == 2 && stderr.contains("python_executable_missing"),
        &format!("expected refusal [python_executable_missing] with exit 2, got {code}: {stderr}"),
    )?;
    expect(
        !lock_path(&home).exists(),
        "a refusing launcher touched the runtime directory",
    )
}

/// No manifest in the environment: the launcher maintains the cache. The
/// first start generates it with the configured interpreter and answers
/// discovery from it without a worker; the second start hits it; changed
/// settings regenerate it instead of refusing the start.
fn shim_cache_is_generated_then_hit_then_regenerated() -> Result<(), String> {
    let home = case_dir("shim-cache");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));

    let (mut session, trace) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut session, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("discovery was not served from the generated cache: {reply}"),
    )?;
    session.send(&json!({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}));
    let reply = session.read();
    expect(
        reply["result"]["tools"][0]["name"] == json!("stand_in_tool"),
        &format!("tools/list was not served from the generated cache: {reply}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    let events = trace_events(&trace);
    expect(
        events
            .iter()
            .any(|(event, facts)| event == "manifest_cache" && facts == "state=regenerated"),
        &format!("the cache was not recorded as regenerated: {events:?}"),
    )?;
    expect(
        !events.iter().any(|(event, _)| event == "worker_spawned"),
        &format!("discovery started a worker: {events:?}"),
    )?;
    expect(
        cache_path(&home).is_file(),
        "the cache file was not written",
    )?;
    expect(
        !lock_path(&home).exists(),
        "the record was kept after a clean close",
    )?;

    let (mut session, trace) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut session, 1);
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    let events = trace_events(&trace);
    expect(
        reply["result"] == stand_in_initialize_result()
            && events
                .iter()
                .any(|(event, facts)| event == "manifest_cache" && facts == "state=hit"),
        &format!("the second start did not hit the cache: {events:?}"),
    )?;

    let mut changed = settings.clone();
    changed["_comment"] = json!("changed after the cache was generated");
    let (mut session, trace) = spawn_launcher(&home, &changed, &[]);
    let reply = initialize(&mut session, 1);
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    let states: Vec<String> = trace_events(&trace)
        .into_iter()
        .filter(|(event, _)| event == "manifest_cache")
        .map(|(_, facts)| facts)
        .collect();
    expect(
        reply["result"] == stand_in_initialize_result()
            && states.len() == 2
            && states[0].starts_with("state=unusable reason=the settings changed")
            && states[1] == "state=regenerated",
        &format!("changed settings did not regenerate the cache: {states:?}"),
    )?;
    expect(
        !stderr.contains("manifest_stale"),
        &format!("the default cache refused the start: {stderr}"),
    )
}

/// No worker binding in the environment: the worker is the Python server
/// under the configured interpreter, and its own bring-up reply agrees with
/// the manifest the discovery came from.
fn shim_worker_defaults_to_the_configured_interpreter_and_agrees() -> Result<(), String> {
    let home = case_dir("shim-worker-default");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let (mut session, trace) = spawn_launcher(&home, &settings, &[]);
    let _ = initialize(&mut session, 1);
    let reply = call_stand_in_tool(&mut session, 3);
    expect(
        reply["result"]["served_by"] == json!("worker"),
        &format!("the tool call was not served by the worker: {reply}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    let events = trace_events(&trace);
    expect(
        events.iter().any(|(event, _)| event == "worker_spawned")
            && events.iter().any(|(event, facts)| {
                event == "manifest_cross_check" && facts == "method=initialize agrees=true"
            }),
        &format!(
            "the worker was not started from the settings, or the check did not agree: {events:?}"
        ),
    )?;
    expect(
        !lock_path(&home).exists(),
        "the record was kept after a clean close",
    )
}

/// A manifest that is consistent and bound to this startup but records other
/// bytes than the server answers: discovery may have used it until the worker
/// ran. From the disagreement on, the session goes through the worker, the
/// cache is removed for the next start, and the session still ends clean.
fn a_disagreeing_manifest_is_dropped_for_the_rest_of_the_session() -> Result<(), String> {
    let home = case_dir("shim-disagree");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let (mut session, _) = spawn_launcher(&home, &settings, &[]);
    let _ = initialize(&mut session, 1);
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(
        code == 0,
        &format!("the seeding session failed: {code}: {stderr}"),
    )?;
    tamper_cached_initialize(&cache_path(&home));

    let (mut session, trace) = spawn_launcher(&home, &settings, &[]);
    let first = initialize(&mut session, 1);
    expect(
        first["result"]["serverInfo"]["name"] == json!("other-server"),
        &format!("the tampered manifest was not the one in use: {first}"),
    )?;
    let reply = call_stand_in_tool(&mut session, 3);
    expect(
        reply["result"]["served_by"] == json!("worker"),
        &format!("the tool call was not served after the disagreement: {reply}"),
    )?;
    let second = initialize(&mut session, 4);
    expect(
        second["result"]["serverInfo"]["name"] == json!("stand-in-server"),
        &format!("a later request still used the dropped manifest: {second}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    expect(
        stderr.contains("disagrees with the running server"),
        &format!("the disagreement was not reported: {stderr}"),
    )?;
    let events = trace_events(&trace);
    expect(
        events.iter().any(|(event, facts)| {
            event == "manifest_cross_check" && facts == "method=initialize agrees=false"
        }),
        &format!("the check did not record the disagreement: {events:?}"),
    )?;
    expect(
        !cache_path(&home).exists(),
        "the cache that disagreed was left for the next start",
    )?;
    expect(
        !lock_path(&home).exists(),
        "the record was kept after a clean close",
    )
}

/// An explicit manifest is bound to the settings bytes it was generated
/// under. The launcher never writes it. With a configured interpreter the
/// launcher answers discovery from the cache in the runtime directory, so a
/// client that names a stale file is served after the settings change.
fn a_stale_explicit_manifest_is_left_alone_and_the_cache_answers() -> Result<(), String> {
    let home = case_dir("shim-explicit");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let settings_path = home.join("settings.json");
    std::fs::write(
        &settings_path,
        serde_json::to_string(&settings).expect("settings"),
    )
    .expect("write settings");
    let manifest = home.join("explicit.json");
    let status = Command::new(&python)
        .args([
            "-m",
            "comsol_mcp.discovery_manifest",
            "generate",
            "--output",
        ])
        .arg(&manifest)
        .env("COMSOL_MCP_SETTINGS_PATH", &settings_path)
        .status()
        .expect("stand-in generator runs");
    expect(
        status.success() && manifest.is_file(),
        "the stand-in generator did not write the explicit manifest",
    )?;
    let before = std::fs::read(&manifest).expect("read manifest");
    let mut changed = settings.clone();
    changed["_comment"] = json!("changed after the explicit manifest was generated");
    let (mut session, trace) = spawn_launcher(
        &home,
        &changed,
        &[("COMSOL_MCP_DISCOVERY_MANIFEST", &manifest.to_string_lossy())],
    );
    let reply = initialize(&mut session, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("a stale explicit manifest left the session unserved: {reply}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    expect(
        std::fs::read(&manifest).expect("read manifest") == before,
        "the launcher wrote the file the environment names",
    )?;
    expect(
        home.join("runtime").join("shim-discovery.json").is_file(),
        "the cache in the runtime directory was not generated",
    )?;
    let events = trace_events(&trace);
    expect(
        events
            .iter()
            .any(|(event, facts)| event == "manifest_explicit" && facts == "state=stale_not_used")
            && events
                .iter()
                .any(|(event, facts)| event == "manifest_cache" && facts == "state=regenerated"),
        &format!("the trace does not show the fallback: {events:?}"),
    )
}

/// Without an interpreter and without a worker command nothing could answer
/// a request. The launcher refuses and names the setting that changes that.
fn a_stale_explicit_manifest_with_nothing_to_answer_refuses() -> Result<(), String> {
    let home = case_dir("shim-explicit-none");
    let settings = launcher_settings(&home, "shim", None);
    let manifest = home.join("explicit.json");
    std::fs::write(&manifest, "not a manifest").expect("write manifest");
    let (mut session, _) = spawn_launcher(
        &home,
        &settings,
        &[("COMSOL_MCP_DISCOVERY_MANIFEST", &manifest.to_string_lossy())],
    );
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(
        code == 2
            && stderr.contains("cannot be used")
            && stderr.contains("Set the Python interpreter"),
        &format!("expected a refusal that names the interpreter, got {code}: {stderr}"),
    )
}

/// A client configured before 0.8.3 names a manifest and a worker command
/// but no interpreter. A stale manifest does not stop it: the worker answers.
fn a_legacy_client_with_a_stale_manifest_serves_through_its_worker() -> Result<(), String> {
    let home = case_dir("shim-explicit-legacy");
    let manifest = home.join("explicit.json");
    std::fs::write(&manifest, "not a manifest").expect("write manifest");
    let mut session = spawn_shim_with_env(
        &home,
        "echo",
        &[("COMSOL_MCP_DISCOVERY_MANIFEST", &manifest.to_string_lossy())],
    );
    let hello = initialize(&mut session, 1);
    expect(
        hello.get("id") == Some(&json!(1)) && hello.get("result").is_some(),
        &format!("the legacy client was not served: {hello}"),
    )?;
    let (code, stderr) = session.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    expect(
        std::fs::read_to_string(&manifest).expect("read manifest") == "not a manifest",
        "the launcher wrote the file the environment names",
    )
}

// ---------------------------------------------------------------------------
// Launch phase controls (0.8.3: the record says whether a worker ever started)
// ---------------------------------------------------------------------------

/// Read the admission record a running session holds.
fn live_record(home: &Path) -> Value {
    serde_json::from_slice(&std::fs::read(lock_path(home)).expect("record"))
        .expect("record is JSON")
}

fn hard_kill(session: &mut Session) {
    session
        .proc
        .kill()
        .expect("the client ends the session hard");
    let _ = session.proc.wait();
}

/// What the evidence of a recovered launch-phase record must say on the
/// platform the control runs on. `phase` is the phase the stale record
/// carried, or `None` for a record that had none.
///
/// Common to both platforms: the evidence carries the phase the stale record
/// carried (none when the record had none), lists no live descendant and no
/// independent owner, and finds no solver lease. What the recovery rests on
/// differs. On Windows the job died with the host's only handle, so the
/// recovery rests on the launch-phase contract: the evidence says which
/// membership was not read and what was checked in its place, and does not
/// claim machine-verified listeners. On POSIX the session stays readable
/// after the host's death, the kernel membership decides, and the evidence
/// names that scope and claims no gap.
fn expect_recovery_evidence(cleanup: &Value, phase: Option<&str>) -> Result<(), String> {
    match phase {
        Some(phase) => expect(
            cleanup["launch_phase"] == json!(phase),
            &format!("the recovery evidence does not name the phase: {cleanup}"),
        ),
        None => expect(
            cleanup.get("launch_phase").is_none(),
            &format!("the stale record had no phase, yet the evidence names one: {cleanup}"),
        ),
    }?;
    expect(
        cleanup["descendants"]["live"] == json!([]),
        &format!("a live descendant is listed: {cleanup}"),
    )?;
    expect(
        cleanup["descendants"]["independent_owners"] == json!([]),
        &format!("an independent owner is listed: {cleanup}"),
    )?;
    expect(
        cleanup["solver_lease"]["state"] == json!("absent"),
        &format!("the solver lease is not absent: {cleanup}"),
    )?;
    #[cfg(windows)]
    {
        // What stood in for the membership that could not be read, by phase:
        // the admission's DISCOVERY_SCOPE and WORKER_SCOPE.
        const DISCOVERY: &str =
            "the host recorded that it started no worker; no live child of it remains";
        const WORKER: &str = "the host recorded its worker; the worker is gone, and no live \
                               child of the host or of the worker remains";
        let checked = match phase {
            Some("discovery") => DISCOVERY,
            Some("worker") => WORKER,
            other => {
                return Err(format!(
                    "behind a lost job, Windows recovers only a record that names a phase; \
                     got {other:?}"
                ));
            }
        };
        expect(
            cleanup["descendants"]["scope"] == json!(checked),
            &format!(
                "the recovery evidence does not say what stood in for the membership: {cleanup}"
            ),
        )?;
        expect(
            cleanup["descendants"]["unavailable"]
                == json!("the recorded containment cannot be read after the host exited"),
            &format!("the recovery evidence does not name the gap: {cleanup}"),
        )?;
        expect(
            cleanup["descendants"]["not_machine_verified"]
                == json!("kernel membership of the host containment"),
            &format!("the recovery evidence does not say what was not verified: {cleanup}"),
        )?;
        expect(
            cleanup["listeners"]["method"] == json!("not_machine_verified"),
            &format!(
                "the listeners are claimed as verified although the membership was not \
                 read: {cleanup}"
            ),
        )?;
        expect(
            cleanup["basis"] == json!("launch_phase_contract"),
            &format!("the recovery evidence does not name the contract: {cleanup}"),
        )?;
        expect(
            cleanup["contract"]["decision"] == json!("caller decision 2026-12-01, option A"),
            &format!("the recovery evidence does not name the decision: {cleanup}"),
        )?;
    }
    #[cfg(unix)]
    {
        expect(
            cleanup["descendants"]["scope"]
                == json!("kernel membership of the recorded host containment"),
            &format!(
                "the recovery evidence does not say that the kernel membership decided: \
                 {cleanup}"
            ),
        )?;
        for key in ["unavailable", "not_machine_verified"] {
            expect(
                cleanup["descendants"].get(key).is_none(),
                &format!(
                    "the membership was read, yet the evidence claims the gap `{key}`: \
                     {cleanup}"
                ),
            )?;
        }
        for key in ["basis", "contract"] {
            expect(
                cleanup.get(key).is_none(),
                &format!(
                    "the kernel membership decided, yet the evidence claims `{key}`: \
                     {cleanup}"
                ),
            )?;
        }
        expect(
            cleanup["listeners"]["method"] == json!("owned_process_absence"),
            &format!(
                "the listeners are not attributed to the absence of every process: \
                 {cleanup}"
            ),
        )?;
    }
    Ok(())
}

/// The evidence names the worker the stale record listed, as one that went
/// with its host.
fn expect_recorded_worker_gone(cleanup: &Value, kept: &Value) -> Result<(), String> {
    let recorded = kept["owned_processes"]
        .as_array()
        .expect("the stale record lists the processes it owned")
        .iter()
        .find(|owned| owned["role"] == json!("worker"))
        .expect("the stale record lists its worker");
    let listed = cleanup["owned_processes"].as_array().is_some_and(|items| {
        items.iter().any(|item| {
            item["pid"] == recorded["pid"]
                && item["role"] == json!("worker")
                && item["state"] == json!("stale")
        })
    });
    expect(
        listed,
        &format!(
            "the recovery evidence does not name the worker that went with its host: \
             {cleanup}"
        ),
    )
}

/// Whether the session the record names has no live process.
///
/// POSIX only. The record names the session its host led, and a session
/// stays readable after the host's death: the kernel answers for every
/// process in it. A process that exited but is not reaped yet is a zombie
/// and does not count, and a process that left the table while the table
/// was being read is gone. A slot that cannot be read for any other reason
/// is not taken as gone.
#[cfg(unix)]
fn session_is_empty(recorded: u32) -> bool {
    let Ok(entries) = std::fs::read_dir("/proc") else {
        return false;
    };
    for entry in entries.flatten() {
        let Some(pid) = entry
            .file_name()
            .to_str()
            .and_then(|text| text.parse::<u32>().ok())
        else {
            continue;
        };
        let stat = match std::fs::read_to_string(format!("/proc/{pid}/stat")) {
            Ok(stat) => stat,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => continue,
            Err(_) => return false,
        };
        let Some(tail) = stat.rsplit(')').next() else {
            return false;
        };
        let fields: Vec<&str> = tail.split_whitespace().collect();
        // state(0) ppid(1) pgrp(2) session(3)
        if fields.len() <= 3 {
            return false;
        }
        if fields[3].parse::<u32>().ok() == Some(recorded) && fields.first() != Some(&"Z") {
            return false;
        }
    }
    true
}

/// The session the stale record names.
#[cfg(unix)]
fn recorded_session(kept: &Value) -> u32 {
    u32::try_from(
        kept["containment"]["id"]
            .as_u64()
            .expect("the record names its session"),
    )
    .expect("the session id fits a u32")
}

/// Wait, bounded, until the session the stale record names has no live
/// process. POSIX only: a worker there is in no job; it follows its host
/// out when its stdin closes, and that takes a moment.
#[cfg(unix)]
fn wait_session_empty(kept: &Value, timeout: Duration) -> bool {
    let recorded = recorded_session(kept);
    let deadline = Instant::now() + timeout;
    loop {
        if session_is_empty(recorded) {
            return true;
        }
        if Instant::now() >= deadline {
            return false;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
}

/// A discovery-only session never starts a worker. The client ends it hard.
/// The record stays and says so, and the next start recovers it alone.
///
/// What the recovery rests on is decided by the platform; see
/// `expect_recovery_evidence`. Either way the evidence names the previous
/// host and no worker, the recovered session is a full one whose tool call
/// starts its own worker, and its clean exit releases the record.
fn a_discovery_only_session_is_recovered_after_a_hard_kill() -> Result<(), String> {
    let home = case_dir("discovery-recover");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let (mut first, _) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut first, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("the first session did not answer discovery: {reply}"),
    )?;
    hard_kill(&mut first);
    let kept = live_record(&home);
    expect(
        kept["launch"]["phase"] == json!("discovery") && kept["state"] == json!("active"),
        &format!("the kept record does not say that no worker started: {kept}"),
    )?;
    // A discovery-only host started no worker, so its session is empty as
    // soon as the host is gone; the control still proves it before relying
    // on it.
    #[cfg(unix)]
    expect(
        wait_session_empty(&kept, Duration::from_secs(10)),
        "the session of the discovery-only host could not be proven empty in time",
    )?;

    let (mut second, trace) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut second, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("the next start did not recover the discovery-only record: {reply}"),
    )?;
    let record = live_record(&home);
    let recovered = &record["recovered_from"];
    expect(
        recovered["pid"] == kept["pid"],
        &format!("the recovery evidence names another host: {record}"),
    )?;
    expect_recovery_evidence(&recovered["cleanup"], Some("discovery"))?;
    expect(
        recovered["cleanup"]["owned_processes"] == json!([]),
        &format!("a discovery-only host recorded no worker, yet one is listed: {record}"),
    )?;
    // The recovered session is a full one: a tool call starts its worker.
    let answer = call_stand_in_tool(&mut second, 3);
    expect(
        answer["result"]["served_by"] == json!("worker"),
        &format!("the recovered session did not serve a tool call: {answer}"),
    )?;
    let (code, stderr) = second.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    expect(
        !lock_path(&home).exists(),
        "the recovered session left its record behind after a clean exit",
    )?;
    expect(
        trace_events(&trace)
            .iter()
            .any(|(event, facts)| event == "manifest_cache" && facts == "state=hit"),
        "the recovered session reused the cache",
    )
}

/// A session that recorded a worker is ended hard. Once no process of that
/// host is left, the next start recovers the record: the evidence names the
/// worker that went with it, and the recovered session is a full one whose
/// own worker serves and whose clean exit releases the record.
///
/// On Windows the worker tree was in the shim's kill-on-close job and is
/// gone with the host, so the recovery rests on the launch-phase contract.
/// On POSIX the worker is in no job: it follows its host out when its stdin
/// closes, the session stays readable, and the kernel membership decides
/// the recovery. The control waits, bounded, until the session is empty
/// before it starts the next session, so that what it asserts is the
/// recovery of a session whose members are gone.
fn a_worker_session_killed_hard_is_recovered_on_the_contract() -> Result<(), String> {
    let home = case_dir("worker-hard-kill");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let (mut first, _) = spawn_launcher(&home, &settings, &[]);
    let _ = initialize(&mut first, 1);
    let answer = call_stand_in_tool(&mut first, 3);
    expect(
        answer["result"]["served_by"] == json!("worker"),
        &format!("the first session did not start a worker: {answer}"),
    )?;
    hard_kill(&mut first);
    let kept = live_record(&home);
    expect(
        kept["launch"]["phase"] == json!("worker") && kept["state"] == json!("active"),
        &format!("the kept record does not say that a worker started: {kept}"),
    )?;
    #[cfg(unix)]
    expect(
        wait_session_empty(&kept, Duration::from_secs(10)),
        "the session of the previous host could not be proven empty in time",
    )?;

    let (mut second, trace) = spawn_launcher(&home, &settings, &[]);
    let reply = initialize(&mut second, 1);
    expect(
        reply["result"] == stand_in_initialize_result(),
        &format!("the next start did not recover the worker record: {reply}"),
    )?;
    let record = live_record(&home);
    let recovered = &record["recovered_from"];
    expect(
        recovered["pid"] == kept["pid"],
        &format!("the recovery evidence names another host: {record}"),
    )?;
    expect_recovery_evidence(&recovered["cleanup"], Some("worker"))?;
    expect_recorded_worker_gone(&recovered["cleanup"], &kept)?;
    // The recovered session is a full one: its own worker starts and serves.
    let answer = call_stand_in_tool(&mut second, 3);
    expect(
        answer["result"]["served_by"] == json!("worker"),
        &format!("the recovered session did not serve a tool call: {answer}"),
    )?;
    let (code, stderr) = second.finish(Duration::from_secs(15));
    expect(code == 0, &format!("exit {code}: {stderr}"))?;
    expect(
        !lock_path(&home).exists(),
        "the recovered session left its record behind after a clean exit",
    )?;
    expect(
        trace_events(&trace)
            .iter()
            .any(|(event, facts)| event == "manifest_cross_check" && facts.contains("agrees=true")),
        "the recovered session checked its worker against the manifest",
    )
}

/// A record written before the phase was recorded says nothing about what
/// the host started, so it cannot carry the launch-phase contract.
///
/// On Windows the host's job died with its only handle: nothing can prove
/// that the host left nothing, so the record keeps the operator flow, as
/// before: the next start refuses and leaves the record as it found it. On
/// POSIX the session is still readable: once it has no live process any
/// more, the kernel membership proves the cleanup, and the record is
/// recovered like any other whose containment can be read. The control
/// waits, bounded, until the session is empty, and asserts the recovery
/// only there.
fn a_record_without_a_phase_keeps_the_operator_flow() -> Result<(), String> {
    let home = case_dir("no-phase");
    let python = stand_in_interpreter();
    let settings = launcher_settings(&home, "shim", Some(&python));
    let (mut first, _) = spawn_launcher(&home, &settings, &[]);
    let _ = initialize(&mut first, 1);
    let answer = call_stand_in_tool(&mut first, 3);
    expect(
        answer["result"]["served_by"] == json!("worker"),
        &format!("the first session did not start a worker: {answer}"),
    )?;
    hard_kill(&mut first);
    // The same bytes an earlier shim would have left: no launch section.
    let path = lock_path(&home);
    let mut kept = live_record(&home);
    kept.as_object_mut()
        .expect("the record is a JSON object")
        .remove("launch");
    let bytes = serde_json::to_vec_pretty(&kept).expect("record");
    std::fs::write(&path, &bytes).expect("write record");

    // POSIX: the worker of the previous host is in no job; prove first that
    // it is gone, so that what is asserted below is the recovery of a
    // session whose members disappeared.
    #[cfg(unix)]
    expect(
        wait_session_empty(&kept, Duration::from_secs(10)),
        "the session of the previous host could not be proven empty in time",
    )?;

    let (mut second, _) = spawn_launcher(&home, &settings, &[]);
    #[cfg(windows)]
    {
        let (code, stderr) = second.finish(Duration::from_secs(15));
        expect(
            code == 2 && stderr.contains("admission_state_uncertain"),
            &format!("expected the operator flow with exit 2, got {code}: {stderr}"),
        )?;
        expect(
            !live_record(&home).get("launch").is_some(),
            "the record was kept as it was",
        )?;
        expect(
            std::fs::read(&path).expect("record") == bytes,
            "the record was kept as it was, byte for byte",
        )?;
    }
    #[cfg(unix)]
    {
        let reply = initialize(&mut second, 1);
        expect(
            reply["result"] == stand_in_initialize_result(),
            &format!("a record without a phase was not recovered from an empty session: {reply}"),
        )?;
        let record = live_record(&home);
        let recovered = &record["recovered_from"];
        expect(
            recovered["pid"] == kept["pid"],
            &format!("the recovery evidence names another host: {record}"),
        )?;
        expect_recovery_evidence(&recovered["cleanup"], None)?;
        expect_recorded_worker_gone(&recovered["cleanup"], &kept)?;
        // The recovered session is a full one: a tool call starts its worker.
        let answer = call_stand_in_tool(&mut second, 3);
        expect(
            answer["result"]["served_by"] == json!("worker"),
            &format!("the recovered session did not serve a tool call: {answer}"),
        )?;
        let (code, stderr) = second.finish(Duration::from_secs(15));
        expect(code == 0, &format!("exit {code}: {stderr}"))?;
        expect(
            !lock_path(&home).exists(),
            "the recovered session left its record behind after a clean exit",
        )?;
    }
    Ok(())
}
