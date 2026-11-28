use std::io::{self, BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};
use std::sync::{Arc, Mutex};

struct Core {
    child: Child,
    stdin: ChildStdin,
    stdout: BufReader<ChildStdout>,
}

impl Drop for Core {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[derive(Default)]
struct CoreState(Arc<Mutex<Option<Core>>>);

fn spawn_core() -> io::Result<Core> {
    let directory = std::env::var_os("RW_CORE_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../core"))
        .canonicalize()?;
    let mut command = Command::new("uv");
    command
        .args(["run", "--project"])
        .arg(&directory)
        .args(["rw", "rpc"])
        .current_dir(&directory)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let mut child = command.spawn()?;
    let stdin = child.stdin.take().expect("stdin is piped");
    let stdout = BufReader::new(child.stdout.take().expect("stdout is piped"));
    Ok(Core {
        child,
        stdin,
        stdout,
    })
}

/// Relay one JSON line without mixing subprocess logs into the protocol.
pub fn relay<W: Write, R: BufRead>(
    writer: &mut W,
    reader: &mut R,
    request: &str,
) -> Result<String, String> {
    validate_request(request)?;
    writeln!(writer, "{request}").map_err(|error| format!("write to core failed: {error}"))?;
    writer
        .flush()
        .map_err(|error| format!("flush to core failed: {error}"))?;
    let mut reply = String::new();
    reader
        .read_line(&mut reply)
        .map_err(|error| format!("read from core failed: {error}"))?;
    if !reply.ends_with('\n') {
        return Err("geometry core exited".into());
    }
    reply.pop();
    if reply.ends_with('\r') {
        reply.pop();
    }
    Ok(reply)
}

fn validate_request(request: &str) -> Result<(), String> {
    if request.trim().is_empty() || request.contains(['\r', '\n']) {
        return Err("request must be a single JSON line".into());
    }
    Ok(())
}

#[tauri::command]
async fn rpc_call(state: tauri::State<'_, CoreState>, request: String) -> Result<String, String> {
    validate_request(&request)?;
    let core_state = Arc::clone(&state.0);
    tauri::async_runtime::spawn_blocking(move || {
        let mut slot = core_state
            .lock()
            .map_err(|_| "geometry core state is unavailable")?;
        if slot.is_none() {
            *slot = Some(spawn_core().map_err(|error| {
                format!("geometry core failed to start (check uv on PATH and RW_CORE_DIR): {error}")
            })?);
        }
        let core = slot.as_mut().expect("core is running");
        let result = relay(&mut core.stdin, &mut core.stdout, &request);
        if result.is_err() {
            *slot = None;
        }
        result
    })
    .await
    .map_err(|error| format!("geometry core relay stopped: {error}"))?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(CoreState::default())
        .invoke_handler(tauri::generate_handler![rpc_call])
        .run(tauri::generate_context!())
        .expect("error while running RailWaffle");
}
