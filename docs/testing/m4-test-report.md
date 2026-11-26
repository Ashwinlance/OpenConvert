# M4 Test Report (desktop app, Windows)

**Date:** 2026-11-26. **Host:** Windows 11, WebView2 158, Rust 1.100 (MSVC), Tauri 2.12.7 (crate, pinned in Cargo.lock) with @tauri-apps/cli 2.1.0, PyInstaller 6.22, Python 3.12.

**Artifact:** `dist/desktop/OpenConvert_0.1.0_x64-setup.exe`
- NSIS installer, per-user, so no admin rights are needed.
- 47 MB download, 145 MB installed.
- SHA-256 `579a250855381d8bf16f743c063f35d69e0e06b0326761eb7bd7e4bc36518c75`.
- **Not code-signed.** Windows SmartScreen will warn.

## Architecture under test
- The Tauri 2 shell (Rust, 3 MB) starts the **frozen OpenConvert server (sidecar)** on `127.0.0.1:<random port>`.
- A **per-launch random token** (256-bit) is passed only through an environment variable, then injected into the page with an initialization script.
- The window can only navigate to its loading page or the local server.
- The server enforces the token and a Host allow-list, which blocks DNS rebinding from websites.
- Sandboxed engine tasks re-enter the frozen executable (`--openconvert-worker`) inside Windows Job Objects. Processes are now created **suspended and resumed only after Job assignment** (KI-003 closed).
- Bundled engines: Pillow, FFmpeg 7.1, pypdf, PDFium and the Python archive modules. Heavier engines (LibreOffice, Ghostscript, Calibre, Tesseract, 7-Zip, qpdf) are used if they are installed on the PC, and are otherwise shown as unavailable with the reason.

## Results

| Check | Result |
|---|---|
| Python suite on host, including the new desktop-mode test | see the final run below |
| Playwright e2e (12 tests) **against the frozen sidecar in token mode**, with the token injected exactly as the shell does it | **12/12** |
| `tests/desktop/desktop_check.py` against the **installed app** | **13/13** |
| …sidecar start time | 1.1–2.3 s |
| …token required (401), DNS-rebinding guard (421), desktop mode, UI served | pass |
| …bundled engines available | ffmpeg, pdfium, pillow, pypdf, stdlib-archive |
| …real conversions (PNG→WebP, WAV→MP3, PDF merge), outputs byte-checked | pass |
| …**TCP connections owned by OpenConvert processes: none to non-loopback addresses** (5–9 endpoints audited) | pass |
| …normal window close leaves no background processes | pass |
| …**hard-killing the app**: the sidecar notices its parent died and exits (no orphan server) | pass |
| Visual check of the real window (screenshots) | Branded loading screen, then the converter UI; desktop wording; logo in the title bar |
| Two instances at once | both work (separate servers and tokens) |

## Defects found and fixed during M4

| # | Defect | Fix |
|---|---|---|
| 1 | KI-003: a short unconfined window before Job Object assignment | `CREATE_SUSPENDED` → assign to the Job → `NtResumeProcess`. All sandbox tests pass |
| 2 | The frozen app could not start sandboxed workers (`python -m` does not exist in a frozen exe) | The worker re-enters the bundled executable with `--openconvert-worker` |
| 3 | `EventSource` cannot send an Authorization header, so live progress would fail in token mode | The UI polls when a token is present |
| 4 | Sidecar was 365 MB: OpenCV and a second FFmpeg came from the build machine's Python environment | Excluded; now 144 MB |
| 5 | **Bundled FFmpeg was not found after #4**: PyInstaller kept the original filename. The earlier smoke test had passed only through the accidental copy | The launcher looks for `engines/ffmpeg*` |
| 6 | Tauri's bundler could not download its NSIS tools: Avast HTTPS scanning, and the bundler's built-in TLS roots don't include Avast's | The build runs a local caching mirror (`TAURI_BUNDLER_TOOLS_GITHUB_MIRROR`). Downloads go through Python, which verifies TLS against the Windows certificate store. Verification is never disabled |
| 7 | My first mirror handler reset connections on large files | It now serves cached files with Python's standard file handler |
| 8 | Desktop copy said "files are deleted after 24 hours", which suggests the user's own files | It now says "your original files are never changed · OpenConvert's working copies are cleared after 24 hours" |
| 9 | Test-script bugs: the job helper assumed success; the PowerShell connection query printed a template | Fixed: JSON output, explicit failure reporting |

## Not verified / honest gaps
- **Running with networking physically blocked** (firewall rule or no adapter) was not done; it needs admin. Offline operation is shown by the connection audit (no non-loopback connections) and by design (no network code; fonts and assets are local). The **WebView2 runtime's own processes** (a Microsoft component) were not audited.
- **Install location while testing:** I ran the silent install from inside the Claude desktop app, which runs in a Windows package sandbox, so Windows redirected it into that package's storage. The tests ran against that copy. A normal install by you goes to `%LOCALAPPDATA%\OpenConvert` with a Start-menu entry. My test copy was uninstalled.
- **Heavy engines on desktop:** they are detected if installed, but there is no download-on-first-use yet.
- **macOS and Linux desktop builds:** not built (no machines). The Tauri and PyInstaller setup is cross-platform, but that is unverified.
- **Code signing and auto-update:** not set up. Both need a certificate and a founder decision.
- **Per-task overhead:** each sandboxed task starts the frozen executable (about 1 s), so the desktop e2e takes 1.9 minutes against 0.5 minutes on the dev server.
