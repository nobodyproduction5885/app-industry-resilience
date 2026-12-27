//! Native window and owned Python-backend lifecycle for Industry Resilience.

mod manifest;
mod native_files;

use serde::Deserialize;
use std::{
    env, fs,
    io::{BufRead, BufReader, Read},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{mpsc, Mutex},
    thread,
    time::{Duration, Instant},
};
use tauri::{Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

use manifest::verify_runtime;
use native_files::{native_open_csv, native_save_artifact};

#[derive(Debug, Deserialize)]
struct Ready {
    ready: bool,
    endpoint: Option<String>,
    error: Option<String>,
}

pub(crate) struct Runtime {
    child: Mutex<Option<Child>>,
}

impl Runtime {
    fn is_running(&self) -> bool {
        let Ok(mut guard) = self.child.lock() else {
            return false;
        };
        let Some(child) = guard.as_mut() else {
            return false;
        };
        matches!(child.try_wait(), Ok(None))
    }
}

#[derive(Clone, Copy)]
pub(crate) struct NativeAuthority {
    port: u16,
}

impl Runtime {
    fn stop(&self) {
        if let Ok(mut guard) = self.child.lock() {
            if let Some(mut child) = guard.take() {
                // The desktop backend owns stdin as its shutdown channel.
                drop(child.stdin.take());
                let deadline = Instant::now() + Duration::from_secs(5);
                loop {
                    match child.try_wait() {
                        Ok(Some(_)) => break,
                        _ if Instant::now() >= deadline => {
                            let _ = child.kill();
                            let _ = child.wait();
                            break;
                        }
                        _ => thread::sleep(Duration::from_millis(50)),
                    }
                }
            }
        }
    }
}

impl Drop for Runtime {
    fn drop(&mut self) {
        self.stop();
    }
}

fn repo_root() -> Result<PathBuf, Box<dyn std::error::Error>> {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    Ok(manifest
        .parent()
        .ok_or("Tauri manifest has no repository parent")?
        .to_path_buf())
}

fn debug_python(repo: &Path) -> PathBuf {
    if let Ok(value) = env::var("INDUSTRY_RESILIENCE_PYTHON") {
        if !value.trim().is_empty() {
            return PathBuf::from(value);
        }
    }

    #[cfg(windows)]
    {
        let candidate = repo.join(".venv").join("Scripts").join("python.exe");
        if candidate.is_file() {
            return candidate;
        }
    }

    #[cfg(not(windows))]
    {
        let candidate = repo.join(".venv").join("bin").join("python");
        if candidate.is_file() {
            return candidate;
        }
    }

    PathBuf::from("python")
}

fn backend_command(app: &tauri::AppHandle) -> Result<Command, Box<dyn std::error::Error>> {
    if cfg!(debug_assertions) {
        let repo = repo_root()?;
        let mut command = Command::new(debug_python(&repo));
        command
            .arg("src/scripts/run_desktop_backend.py")
            .current_dir(repo);
        return Ok(command);
    }

    let runtime_root = if let Ok(value) = env::var("INDUSTRY_RESILIENCE_BACKEND_ROOT") {
        let candidate = PathBuf::from(value);
        if !candidate.is_absolute() {
            return Err("INDUSTRY_RESILIENCE_BACKEND_ROOT must be absolute.".into());
        }
        candidate
    } else {
        app.path().resource_dir()?.join("backend")
    };
    let verified = verify_runtime(&runtime_root)?;
    let mut command = Command::new(&verified.executable);
    command.current_dir(&verified.root);
    Ok(command)
}

fn authorize_caller(
    window_label: &str,
    current_url: &str,
    expected_port: u16,
    backend_alive: bool,
) -> Result<(), String> {
    if !backend_alive {
        return Err("UNAUTHORIZED_BACKEND".into());
    }
    if window_label != "main" {
        return Err("UNAUTHORIZED_WINDOW".into());
    }
    let url = tauri::Url::parse(current_url).map_err(|_| "UNAUTHORIZED_ORIGIN")?;
    if url.scheme() != "http"
        || url.host_str() != Some("127.0.0.1")
        || url.port() != Some(expected_port)
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return Err("UNAUTHORIZED_ORIGIN".into());
    }
    Ok(())
}

pub(crate) fn authorize_native_caller(
    window: &WebviewWindow,
    authority: &NativeAuthority,
    runtime: &Runtime,
) -> Result<(), String> {
    let url = window.url().map_err(|_| "UNAUTHORIZED_ORIGIN")?;
    authorize_caller(
        window.label(),
        url.as_str(),
        authority.port,
        runtime.is_running(),
    )
}

fn validate_ready(ready: Ready) -> Result<reqwest::Url, Box<dyn std::error::Error>> {
    if !ready.ready {
        let code = ready.error.as_deref().unwrap_or("backend-startup-failed");
        return Err(format!("Desktop backend did not become ready: {code}").into());
    }

    let endpoint = ready
        .endpoint
        .ok_or("Desktop backend omitted its endpoint")?;
    let url = reqwest::Url::parse(&endpoint)?;
    if url.scheme() != "http"
        || url.host_str() != Some("127.0.0.1")
        || url.port().is_none()
        || url.path() != "/"
        || !url.username().is_empty()
        || url.password().is_some()
        || url.query().is_some()
        || url.fragment().is_some()
    {
        return Err("Desktop backend returned an invalid loopback endpoint".into());
    }
    Ok(url)
}

fn wait_for_health(endpoint: &reqwest::Url) -> Result<(), Box<dyn std::error::Error>> {
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(2))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .build()?;
    let health = endpoint.join("api/health")?;
    let deadline = Instant::now() + Duration::from_secs(10);
    let mut last = None;
    while Instant::now() < deadline {
        match client.get(health.clone()).send() {
            Ok(response) if response.status().is_success() => return Ok(()),
            Ok(response) => last = Some(format!("HTTP {}", response.status())),
            Err(error) => last = Some(error.to_string()),
        }
        thread::sleep(Duration::from_millis(100));
    }
    Err(format!(
        "Desktop backend health check timed out{}",
        last.map(|value| format!(": {value}")).unwrap_or_default()
    )
    .into())
}

fn start_runtime(
    app: &tauri::AppHandle,
    app_data: &Path,
) -> Result<(Runtime, reqwest::Url), Box<dyn std::error::Error>> {
    let mut command = backend_command(app)?;
    command
        .env("INDUSTRY_RESILIENCE_APP_DATA", app_data)
        .env("CACHE_DIR", app_data.join("cache"))
        .env("OBSERVABILITY_SNAPSHOT_DIR", app_data.join("observability"))
        .env("INDUSTRY_RESILIENCE_LOG_DIR", app_data.join("logs"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
    }

    let mut child = command.spawn()?;
    let stdout = child
        .stdout
        .take()
        .ok_or("Desktop backend stdout is unavailable")?;
    let stderr = child
        .stderr
        .take()
        .ok_or("Desktop backend stderr is unavailable")?;

    // Drain bounded diagnostics without forwarding potentially sensitive local output.
    thread::spawn(move || {
        let mut reader = BufReader::new(stderr).take(64 * 1024);
        let mut sink = [0_u8; 2048];
        while matches!(reader.read(&mut sink), Ok(n) if n > 0) {}
    });

    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let mut reader = BufReader::new(stdout).take(16 * 1024);
        let mut line = String::new();
        let result = reader.read_line(&mut line).map(|_| line);
        let _ = tx.send(result);
    });

    let startup = (|| -> Result<reqwest::Url, Box<dyn std::error::Error>> {
        let line = rx.recv_timeout(Duration::from_secs(15))??;
        let ready: Ready = serde_json::from_str(&line)?;
        let endpoint = validate_ready(ready)?;
        wait_for_health(&endpoint)?;
        Ok(endpoint)
    })();

    let endpoint = match startup {
        Ok(endpoint) => endpoint,
        Err(error) => {
            let _ = child.kill();
            let _ = child.wait();
            return Err(error);
        }
    };

    Ok((
        Runtime {
            child: Mutex::new(Some(child)),
        },
        endpoint,
    ))
}

fn product_data_root(base: &Path) -> PathBuf {
    base.join("Nobodyworld").join("IndustryResilience")
}

fn prepare_app_data(app: &tauri::AppHandle) -> Result<PathBuf, Box<dyn std::error::Error>> {
    let root = product_data_root(&app.path().local_data_dir()?);
    for child in ["cache", "logs", "observability", "webview"] {
        fs::create_dir_all(root.join(child))?;
    }
    Ok(root)
}

pub fn run() {
    let app = tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            native_open_csv,
            native_save_artifact
        ])
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .setup(|app| {
            let app_data = prepare_app_data(app.handle())?;
            let (runtime, endpoint) = start_runtime(app.handle(), &app_data)?;
            let expected_port = endpoint
                .port()
                .ok_or("Desktop backend endpoint omitted its port")?;
            let webview_url: tauri::Url = endpoint.as_str().parse()?;

            app.manage(NativeAuthority {
                port: expected_port,
            });
            app.manage(runtime);

            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(webview_url))
                .title("Industry Resilience")
                .inner_size(1440.0, 950.0)
                .min_inner_size(700.0, 550.0)
                .data_directory(app_data.join("webview"))
                .on_navigation(move |target| {
                    authorize_caller("main", target.as_str(), expected_port, true).is_ok()
                })
                .on_new_window(|_, _| tauri::webview::NewWindowResponse::Deny)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("Industry Resilience desktop shell could not start");

    app.run(|handle, event| {
        if let tauri::RunEvent::Exit = event {
            if let Some(runtime) = handle.try_state::<Runtime>() {
                runtime.stop();
            }
        }
    });
}

#[cfg(test)]
mod tests {
    use super::{authorize_caller, product_data_root, validate_ready, Ready};
    use std::path::Path;

    // Construct dummy credentials explicitly so fixtures cannot resemble leaked secrets.
    fn credentialed_url(username: &str) -> String {
        let mut url = tauri::Url::parse("http://127.0.0.1:43123/").unwrap();
        url.set_username(username).unwrap();
        url.set_password(Some("synthetic-test-only")).unwrap();
        url.to_string()
    }

    #[test]
    fn accepts_only_owned_loopback_http_endpoints() {
        let with_credentials = credentialed_url("test-user");
        let with_password_only = credentialed_url("");
        let endpoint = validate_ready(Ready {
            ready: true,
            endpoint: Some("http://127.0.0.1:43123".into()),
            error: None,
        })
        .expect("valid endpoint");
        assert_eq!(endpoint.host_str(), Some("127.0.0.1"));
        assert_eq!(endpoint.port(), Some(43123));

        for invalid in [
            "http://localhost:43123",
            "http://0.0.0.0:43123",
            "https://127.0.0.1:43123",
            "http://127.0.0.1",
            "http://127.0.0.1:43123/other",
            "http://user@127.0.0.1:43123/",
            with_credentials.as_str(),
            with_password_only.as_str(),
            "http://127.0.0.1:43123/?query=1",
            "http://127.0.0.1:43123/#fragment",
        ] {
            assert!(validate_ready(Ready {
                ready: true,
                endpoint: Some(invalid.into()),
                error: None,
            })
            .is_err());
        }
    }

    #[test]
    fn command_authority_requires_exact_owned_runtime_origin() {
        let with_credentials = credentialed_url("test-user");
        let with_password_only = credentialed_url("");
        assert!(authorize_caller(
            "main",
            "http://127.0.0.1:43123/compare?industry=311",
            43123,
            true,
        )
        .is_ok());

        for (window, url, port, alive) in [
            ("other", "http://127.0.0.1:43123/", 43123, true),
            ("main", "http://localhost:43123/", 43123, true),
            ("main", "http://0.0.0.0:43123/", 43123, true),
            ("main", "http://127.0.0.2:43123/", 43123, true),
            ("main", "http://example.invalid:43123/", 43123, true),
            ("main", "http://127.0.0.1:43124/", 43123, true),
            ("main", "https://127.0.0.1:43123/", 43123, true),
            ("main", "http://user@127.0.0.1:43123/", 43123, true),
            ("main", with_credentials.as_str(), 43123, true),
            ("main", with_password_only.as_str(), 43123, true),
            ("main", "http://127.0.0.1:43123/", 43123, false),
        ] {
            assert!(
                authorize_caller(window, url, port, alive).is_err(),
                "{window} {url} {port} {alive}"
            );
        }
    }

    #[test]
    fn rejects_backend_failure_records() {
        assert!(validate_ready(Ready {
            ready: false,
            endpoint: None,
            error: Some("frontend-build-missing".into()),
        })
        .is_err());
    }

    #[test]
    fn app_data_uses_nobodyworld_product_namespace() {
        assert_eq!(
            product_data_root(Path::new(r"C:\\Users\\Owner\\AppData\\Local")),
            Path::new(r"C:\\Users\\Owner\\AppData\\Local")
                .join("Nobodyworld")
                .join("IndustryResilience")
        );
    }
}
