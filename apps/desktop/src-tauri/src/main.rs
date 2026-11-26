//! OpenConvert desktop shell.
//!
//! Starts the bundled OpenConvert server (Python sidecar) on 127.0.0.1 with a random port and a
//! per-launch random token, shows a loading page, then points the window at the local server.
//! - The token reaches the page only through an initialization script (never a URL or argv).
//! - The server refuses requests without the token and with any other Host header (DNS rebinding).
//! - The window can only navigate to the loading page or the local server: no remote content.
//! - Nothing here talks to the network; the app works fully offline.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, File};
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::webview::DownloadEvent;
use tauri::{Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder};

struct Sidecar(Mutex<Option<Child>>);

fn free_port() -> std::io::Result<u16> {
    Ok(TcpListener::bind("127.0.0.1:0")?.local_addr()?.port())
}

fn random_token() -> String {
    let mut bytes = [0u8; 32];
    getrandom::getrandom(&mut bytes).expect("OS random number generator unavailable");
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn healthy(port: u16) -> bool {
    let Ok(mut s) = TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), Duration::from_millis(500)) else {
        return false;
    };
    let _ = s.set_read_timeout(Some(Duration::from_secs(2)));
    let req = format!("GET /api/v1/health HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n");
    if s.write_all(req.as_bytes()).is_err() {
        return false;
    }
    let mut buf = [0u8; 64];
    matches!(s.read(&mut buf), Ok(n) if String::from_utf8_lossy(&buf[..n]).contains(" 200 "))
}

fn spawn_sidecar(exe: &PathBuf, port: u16, token: &str, data: &PathBuf) -> std::io::Result<Child> {
    fs::create_dir_all(data)?;
    let log = File::create(data.join("sidecar.log"))?;
    let mut cmd = Command::new(exe);
    cmd.args(["--host", "127.0.0.1", "--port", &port.to_string(), "--data-dir"])
        .arg(data)
        .env("OPENCONVERT_SERVER_AUTH_TOKEN", token) // env, not argv: other local users can read argv
        .env("OPENCONVERT_SERVER_ALLOWED_HOSTS", format!("127.0.0.1:{port},localhost:{port}"))
        .env("OPENCONVERT_SERVER_DESKTOP", "1")
        .env("OPENCONVERT_SERVER_RETENTION_S", "86400")
        .env("OPENCONVERT_PARENT_PID", std::process::id().to_string()) // sidecar exits if we die
        .stdin(Stdio::null())
        .stdout(Stdio::from(log.try_clone()?))
        .stderr(Stdio::from(log));
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    cmd.spawn()
}

/// The window may show only the bundled loading page or the local server. Compares the parsed
/// scheme, host and port: a string-prefix test would let `http://127.0.0.1:PORT@evil.example/`
/// (user-info) or `http://tauri.localhost.evil.example/` through.
fn navigation_allowed(url: &Url, port: u16) -> bool {
    if !url.username().is_empty() || url.password().is_some() {
        return false;
    }
    match (url.scheme(), url.host_str(), url.port()) {
        ("http", Some("127.0.0.1"), Some(p)) => p == port,
        ("http", Some("tauri.localhost"), None) | ("tauri", Some("localhost"), None) => true,
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ok(u: &str) -> bool {
        navigation_allowed(&u.parse().unwrap(), 5000)
    }

    #[test]
    fn allows_local_server_and_loading_page() {
        assert!(ok("http://127.0.0.1:5000/"));
        assert!(ok("http://127.0.0.1:5000/history?x=1"));
        assert!(ok("http://tauri.localhost/index.html"));
        assert!(ok("tauri://localhost/index.html"));
    }

    #[test]
    fn rejects_lookalikes() {
        assert!(!ok("http://127.0.0.1:5000@evil.example/"));
        assert!(!ok("http://127.0.0.1:50001/"));
        assert!(!ok("http://127.0.0.1:5001/"));
        assert!(!ok("http://tauri.localhost.evil.example/"));
        assert!(!ok("http://tauri.localhost@evil.example/"));
        assert!(!ok("https://127.0.0.1:5000/"));
        assert!(!ok("http://localhost:5000/"));
        assert!(!ok("tauri://evil.example/"));
        assert!(!ok("https://example.com/"));
        assert!(!ok("file:///C:/Windows/win.ini"));
        assert!(!ok("javascript:alert(1)"));
    }
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let port = free_port()?;
            let token = random_token();
            let exe_name = if cfg!(windows) { "openconvert-sidecar.exe" } else { "openconvert-sidecar" };
            let sidecar = app.path().resource_dir()?.join("sidecar").join(exe_name);
            let data = app.path().app_local_data_dir()?;
            let child = spawn_sidecar(&sidecar, port, &token, &data)?;
            app.manage(Sidecar(Mutex::new(Some(child))));

            // Automated tests only: hand the port/token to the harness through a file it chose.
            if let Ok(path) = std::env::var("OPENCONVERT_DESKTOP_TEST_HANDSHAKE") {
                let _ = fs::write(path, serde_json::json!({ "port": port, "token": token }).to_string());
            }

            let origin = format!("http://127.0.0.1:{port}");
            let init = format!(
                "window.__OPENCONVERT__ = Object.freeze({{ token: {}, desktop: true }});",
                serde_json::to_string(&token)?
            );
            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("OpenConvert")
                .inner_size(1120.0, 820.0)
                .min_inner_size(420.0, 560.0)
                .initialization_script(&init)
                .on_navigation(move |url: &Url| navigation_allowed(url, port))
                .on_download(|_webview, event| {
                    // Allow downloads of results; WebView2 saves them to the user's Downloads folder
                    // under the server-provided name. Only the local server can be loaded, so only
                    // OpenConvert outputs can be downloaded.
                    if let DownloadEvent::Finished { success, .. } = event {
                        if !success {
                            eprintln!("download failed");
                        }
                    }
                    true
                })
                .build()?;

            std::thread::spawn(move || {
                let started = Instant::now();
                while started.elapsed() < Duration::from_secs(90) {
                    if healthy(port) {
                        let _ = window.navigate(format!("{origin}/").parse().expect("valid url"));
                        return;
                    }
                    std::thread::sleep(Duration::from_millis(250));
                }
                let _ = window.eval(
                    "document.getElementById('msg').textContent='OpenConvert could not start.';\
                     var e=document.getElementById('err');e.style.display='block';\
                     e.textContent='The local conversion service did not respond. See sidecar.log in the app data folder.';",
                );
            });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("failed to build OpenConvert");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(state) = handle.try_state::<Sidecar>() {
                if let Some(mut child) = state.0.lock().expect("sidecar lock").take() {
                    let _ = child.kill(); // its sandboxed workers die with it (Job Object kill-on-close)
                    let _ = child.wait();
                }
            }
        }
    });
}
