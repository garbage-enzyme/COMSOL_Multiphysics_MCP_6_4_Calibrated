//! Optional durable lifecycle trace, for diagnosing an exit that leaves an
//! admission record behind.
//!
//! Off unless `COMSOL_MCP_SHIM_TRACE` names a file. Every line is flushed and
//! synced when it is written, so the trace shows the last decision the
//! process reached even when the process is killed immediately afterwards.
//! The exit code alone cannot tell "the exit path never ran" from "the
//! cleanup check refused" from "the record release failed"; the trace can.
//!
//! The trace never changes behavior: it only appends to its own file, and
//! the console control handler it installs reports every notification as
//! not handled, so the default handling and the exit code stay as they are.

use std::fs::OpenOptions;
use std::io::Write;
use std::sync::{Mutex, OnceLock};
use std::time::{SystemTime, UNIX_EPOCH};

pub const ENV_TRACE: &str = "COMSOL_MCP_SHIM_TRACE";

static SINK: OnceLock<Mutex<Option<std::fs::File>>> = OnceLock::new();

/// Read the trace file from the environment. Call once, before anything
/// whose decision needs to be seen.
pub fn enable() {
    let sink = SINK.get_or_init(|| Mutex::new(None));
    let Some(path) = std::env::var_os(ENV_TRACE).filter(|path| !path.is_empty()) else {
        return;
    };
    let opened = OpenOptions::new().create(true).append(true).open(path).ok();
    if let Ok(mut guard) = sink.lock() {
        *guard = opened;
    }
}

pub fn enabled() -> bool {
    SINK.get()
        .and_then(|sink| sink.lock().ok())
        .is_some_and(|guard| guard.is_some())
}

/// Append one line: `<unix-ms> <pid> <event> key=value ...`.
pub fn trace(event: &str, facts: &[(&str, String)]) {
    let Some(sink) = SINK.get() else {
        return;
    };
    let mut guard = match sink.lock() {
        Ok(guard) => guard,
        Err(poisoned) => poisoned.into_inner(),
    };
    let Some(file) = guard.as_mut() else {
        return;
    };
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|elapsed| elapsed.as_millis())
        .unwrap_or(0);
    let text = line(millis, std::process::id(), event, facts);
    let _ = file.write_all(text.as_bytes());
    let _ = file.flush();
    let _ = file.sync_all();
}

/// One trace record: `<unix-ms> <pid> <event> key=value ...` and a newline.
/// A value never contains a line break, so one event is always one line.
fn line(millis: u128, pid: u32, event: &str, facts: &[(&str, String)]) -> String {
    let mut text = format!("{millis} {pid} {event}");
    for (key, value) in facts {
        text.push(' ');
        text.push_str(key);
        text.push('=');
        text.extend(
            value
                .chars()
                .map(|c| if c == '\n' || c == '\r' { ' ' } else { c }),
        );
    }
    text.push('\n');
    text
}

/// Facts about how this process was launched: its parent, whether stdin is
/// a terminal, and (Windows) the handle types, console window, and the
/// limits of the job the process was placed in before it does anything.
pub fn start_facts() -> Vec<(&'static str, String)> {
    let mut facts: Vec<(&'static str, String)> = Vec::new();
    facts.push((
        "parent",
        crate::procinfo::own_parent()
            .map(|pid| pid.to_string())
            .unwrap_or_else(|| "unknown".to_owned()),
    ));
    facts.push((
        "stdin_terminal",
        std::io::IsTerminal::is_terminal(&std::io::stdin()).to_string(),
    ));
    facts.extend(windows_facts());
    facts
}

#[cfg(not(windows))]
fn windows_facts() -> Vec<(&'static str, String)> {
    Vec::new()
}

#[cfg(windows)]
fn windows_facts() -> Vec<(&'static str, String)> {
    use std::ffi::c_void;

    #[repr(C)]
    struct IoCounters {
        read_ops: i64,
        write_ops: i64,
        other_ops: i64,
        read_bytes: i64,
        write_bytes: i64,
        other_bytes: i64,
    }
    #[repr(C)]
    struct BasicLimit {
        per_process_user_time: i64,
        per_job_user_time: i64,
        limit_flags: u32,
        minimum_working_set: usize,
        maximum_working_set: usize,
        active_process_limit: u32,
        affinity: usize,
        priority_class: u32,
        scheduling_class: u32,
    }
    #[repr(C)]
    struct ExtendedLimit {
        basic: BasicLimit,
        io: IoCounters,
        process_memory_limit: usize,
        job_memory_limit: usize,
        peak_process_memory: usize,
        peak_job_memory_used: usize,
    }

    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetStdHandle(which: u32) -> *mut c_void;
        fn GetFileType(handle: *mut c_void) -> u32;
        fn GetConsoleWindow() -> *mut c_void;
        fn GetCurrentProcess() -> *mut c_void;
        fn IsProcessInJob(process: *mut c_void, job: *mut c_void, result: *mut i32) -> i32;
        fn QueryInformationJobObject(
            job: *mut c_void,
            class: i32,
            info: *mut c_void,
            length: u32,
            returned: *mut u32,
        ) -> i32;
    }

    const STD_INPUT_HANDLE: u32 = (-10i32) as u32;
    const STD_OUTPUT_HANDLE: u32 = (-11i32) as u32;
    const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION: i32 = 9;
    let handle_type = |which: u32| -> String {
        // 1 disk, 2 character device (a console), 3 pipe, 0 unknown
        unsafe { GetFileType(GetStdHandle(which)).to_string() }
    };
    let mut facts: Vec<(&'static str, String)> = Vec::new();
    facts.push(("stdin_handle_type", handle_type(STD_INPUT_HANDLE)));
    facts.push(("stdout_handle_type", handle_type(STD_OUTPUT_HANDLE)));
    facts.push((
        "console_window",
        unsafe { GetConsoleWindow() as usize }.to_string(),
    ));
    let mut in_job = 0i32;
    let queried = unsafe { IsProcessInJob(GetCurrentProcess(), std::ptr::null_mut(), &mut in_job) };
    if queried != 0 {
        facts.push(("in_job", (in_job != 0).to_string()));
    }
    if in_job != 0 {
        let mut limits = ExtendedLimit {
            basic: BasicLimit {
                per_process_user_time: 0,
                per_job_user_time: 0,
                limit_flags: 0,
                minimum_working_set: 0,
                maximum_working_set: 0,
                active_process_limit: 0,
                affinity: 0,
                priority_class: 0,
                scheduling_class: 0,
            },
            io: IoCounters {
                read_ops: 0,
                write_ops: 0,
                other_ops: 0,
                read_bytes: 0,
                write_bytes: 0,
                other_bytes: 0,
            },
            process_memory_limit: 0,
            job_memory_limit: 0,
            peak_process_memory: 0,
            peak_job_memory_used: 0,
        };
        let ok = unsafe {
            QueryInformationJobObject(
                std::ptr::null_mut(),
                JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                std::ptr::addr_of_mut!(limits).cast(),
                std::mem::size_of::<ExtendedLimit>() as u32,
                std::ptr::null_mut(),
            )
        };
        if ok != 0 {
            // 0x2000 is JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.
            facts.push((
                "job_limit_flags",
                format!("{:#x}", limits.basic.limit_flags),
            ));
        }
    }
    facts
}

/// In trace mode only, record which console notifications arrive.
#[cfg(windows)]
pub mod console {
    use super::trace;
    use std::sync::Once;

    unsafe extern "system" fn handler(kind: u32) -> i32 {
        let event = match kind {
            0 => "console_ctrl_c",
            1 => "console_ctrl_break",
            2 => "console_ctrl_close",
            5 => "console_ctrl_logoff",
            6 => "console_ctrl_shutdown",
            _ => "console_ctrl_other",
        };
        trace(event, &[("kind", kind.to_string())]);
        // FALSE: not handled, so the next handler and then the default
        // handler run exactly as they would without this one.
        0
    }

    static REGISTER: Once = Once::new();

    pub fn install() {
        REGISTER.call_once(|| {
            #[link(name = "kernel32")]
            unsafe extern "system" {
                fn SetConsoleCtrlHandler(
                    handler: Option<unsafe extern "system" fn(u32) -> i32>,
                    add: i32,
                ) -> i32;
            }
            let installed = unsafe { SetConsoleCtrlHandler(Some(handler), 1) } != 0;
            trace("console_handler", &[("installed", installed.to_string())]);
        });
    }
}

#[cfg(test)]
mod tests {
    use super::line;

    #[test]
    fn an_event_without_facts_is_one_short_line() {
        assert_eq!(line(12, 34, "stdin_eof", &[]), "12 34 stdin_eof\n");
    }

    #[test]
    fn facts_are_key_value_pairs_and_a_value_never_breaks_the_line() {
        // Each line-feed and carriage-return character becomes one space.
        let facts = [
            ("clean", "true".to_owned()),
            ("unreadable", "first line\nsecond line\rthird".to_owned()),
        ];
        assert_eq!(
            line(500, 7, "containment", &facts),
            "500 7 containment clean=true unreadable=first line second line third\n"
        );
    }
}
