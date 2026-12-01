# Changelog

All notable changes are recorded in this file. The format follows Keep a Changelog.

## [Unreleased]

Planned as **0.1.0**. Not released: see `RELEASE_CHECKLIST.md` and `docs/release/M5-RELEASE-READINESS-REPORT.md`.

### M5 final closure (2026-12-01)
#### Changed
- **The desktop app bundles OpenConvert's own FFmpeg 7.1.5** (GPL-2.0-or-later).
  - It is built reproducibly from 12 pinned, verified, unmodified upstream sources (`infrastructure/ffmpeg`).
  - Its Corresponding Source archive is created, self-verified and rebuilds the binary byte for byte.
  - It replaces the third-party gyan.dev build, whose complete source could not be obtained.
  - It has the same codecs offered by the app, no network protocols and no hardware encoders. The installer is 35.8 MB, down from 45.4 MB.
- CI: toolchains and actions pinned (SHA); JUnit/coverage reports kept; new PostgreSQL and FFmpeg-from-source jobs; the Windows job runs install/check/uninstall.
#### Fixed
- Scratch folders (working copies of user files) left by a killed process are now removed: at desktop startup, and by the janitor after max(2 × timeout, 6 h).
- The licence collector could silently skip a file on long Windows paths. It now uses extended-length paths and stops the build if a file is missing.
- The 5 crates without licence files now ship upstream texts. The statically linked WebView2 SDK loader's licence is shipped.
- Test harness: processes counted by install-folder path, not name (M5-DESK-01); the 7-Zip test helper uses the engine's lookup.
#### Added
- Encrypted RAR tests with known-password fixtures (rarfile, ISC). Windows 7-Zip 26.06 verified (38/38 RAR tests).
- `tests/desktop/shutdown_soak.py` (close / kill / kill-during-conversion cycles).
- Release docs: FFmpeg source distribution, codec patent review, Rust dependency licences, CI verification, trademark review, code signing policy, contact and disclosure policy, additional verification report, M5 final closure report, SUPPORT.md.

### Security (M5, 2026-11-26)
- **M5-SEC-01, desktop:** the window's navigation lock compared URL string prefixes. It accepted `http://127.0.0.1:PORT@evil.example/`, other ports that start with the same digits, `http://tauri.localhost.evil.example/` and `tauri://<any host>`. It now compares the parsed scheme, host and port, and rejects user-info. Rust unit tests added. The installer was rebuilt with the fix and re-verified on a normal install.

### Fixed (M5)
- **RAR support was claimed but did not work in the default image.** Debian's DFSG 7-Zip has no RAR codecs. The 7-Zip probe now offers RAR only when a RAR decoder is present. With one (non-free `7zip-rar`), real RAR/RAR5/encrypted-RAR extraction is verified: 26/26 tests with libarchive fixtures. The 7-Zip error mapping now detects wrong and missing passwords from the full output.
- POSIX sandbox: each resource limit is applied on its own and never raises a hard limit. One limit that can't be set no longer aborts the task.
- Licence inventory: `cargo metadata` output is decoded as UTF-8 (it was lost on cp1252 consoles).

### Added (M5, release readiness)
- **Licence notices in the installer:** `licenses\` holds the AGPL text, `THIRD_PARTY_NOTICES.md`, a draft `SOURCE-OFFER.txt`, the FFmpeg GPLv3 text and build configuration, NSIS COPYING and the collected component licence files (482 files in total). The inventory is generated from the real build (`infrastructure/licenses/collect_desktop.py`), with 274 components. Docker inventories cover 643 Debian and 23 Python packages.
- Tests:
  - real RAR fixtures (libarchive 3.7.7, BSD-2) with malformed, truncated, wrong-password, traversal, symlink/hardlink, nested and duplicate-name cases;
  - `tests/desktop/normal_install_check.ps1` (install, check, uninstall);
  - `tests/desktop/firewall_offline_test.ps1` (temporary outbound block);
  - `desktop_check.py` now checks scratch cleanup and reports slow process exits.
- CI: pytest `-rs` (skip reasons in logs), a coverage gate of 75%, ruff over all Python, the in-image suite with skip reasons, and desktop shell unit tests.
- Docs: `RELEASE_CHECKLIST.md`, `docs/release/LICENSING-REVIEW.md`, `KNOWN-LIMITATIONS.md`, `SOURCE-DISTRIBUTION.md` and `evidence/`. The desktop install guide now covers checksums, silent install, and the data the uninstaller leaves.

### Changed (M5)
- The sidecar excludes unused packages (`_pytest`, setuptools, dotenv, websockets, watchfiles and others). The installer is 45.4 MB, down from 47.0 MB.
- The M3 test report now carries a correction of its RAR claim.

### Added (M4, desktop, 2026-11-26)
- `apps/desktop`: Tauri 2 shell (Rust) with the frozen OpenConvert server as a sidecar.
  - Per-launch token, Host allow-list, navigation locked to the local server.
  - Downloads saved to the Downloads folder.
  - Branded loading screen and app icons (original two-arrow mark).
  - The sidecar exits if the app dies.
- Windows NSIS installer (per-user, 47 MB): `python apps/desktop/build.py all`.
- Server: `desktop` mode, `allowed_hosts` DNS-rebinding guard (HTTP 421). Frozen worker re-entry (`--openconvert-worker`).
- UI: token support (Authorization header, polling instead of SSE in token mode); desktop-specific wording.
- Tests: desktop-mode API test; `tests/desktop/desktop_check.py` for the installed app (token, Host guard, conversions, network audit, close and crash cleanup); Playwright against an external server with token injection.
- Docs: desktop guide, M4 test report, ADR-017/018.

### Fixed
- KI-003: Windows engine processes now start suspended and run only after joining their Job Object.


### Added (M3, self-hosting and more engines, 2026-11-25)
- New engine adapters, all verified inside the image:
  - LibreOffice (DOCX/DOC/ODT/RTF/TXT, XLSX/XLS/ODS/CSV, PPTX/PPT/ODP ↔ PDF and office formats).
  - Ghostscript (PDF compression with 4 levels plus grayscale; never returns a bigger file).
  - qpdf (repair and linearise).
  - PDFium (PDF → PNG/JPG, pages, DPI, password, pixel limit).
  - Calibre (EPUB/MOBI/AZW3/FB2/PDF/DOCX/TXT).
  - OCRmyPDF/Tesseract (searchable PDFs from scans and images).
  - 7-Zip (7z/RAR extraction and conversion, password-protected archives, creating 7z; archives are listed and validated before extraction).
- New formats detected: DOC/XLS/PPT (OLE2 stream names), ODS/ODP, RTF, TXT/CSV (text heuristic), MOBI/AZW3, FB2.
- Generic sandboxed output verification for command-line engines (`verify_ops`).
- Self-host stack:
  - A Docker image (Debian 13 trixie, every engine) and `compose.yaml`: an API container plus worker containers on an internal network, with a read-only root filesystem, no capabilities and cgroup limits.
  - A `compose.postgres.yaml` overlay, `.env.example` and a smoke test.
  - The `openconvert-worker` entry point and API-only server mode.
- PostgreSQL store (`PgStore`, SKIP LOCKED). Worker heartbeats, cancellation through the database, re-queueing of stale jobs only, graceful-shutdown re-queueing. SQLite schema v2, upgraded in place.
- `infrastructure/docker/fetch_wheels.py` builds the offline wheelhouse (ADR-014).
- Docs: self-hosting guide, M3 test report, ADR-014/015/016, licensing for the shipped image. CI job for the image, the in-container tests, the Compose stack with PostgreSQL and the isolation probe.

### Fixed
- Linux sandbox: the virtual-memory cap broke multithreaded encoders and Chromium; the CPU-time cap ignored threads (ADR-016).
- Format detection lost the original filename for stored files (CSV/TXT, MOV/M4A/MP4 ties).
- LibreOffice CSV export quoted every cell. 7z error classification. ZIP → 7z missing folder.
- PostgreSQL tests now use isolated throwaway schemas instead of touching live tables.


### Added (M2, server and web UI, 2026-11-25)
- `openconvert-server` (FastAPI):
  - Raw-body streaming uploads with content detection.
  - Jobs API validated at creation time.
  - A job queue persisted in SQLite, with worker threads and restart recovery.
  - SSE progress, cancel and delete.
  - HMAC-signed short-lived downloads.
  - A retention janitor.
  - Anonymous sessions, a CSRF header guard, optional bearer-token mode, rate limiting and security headers (CSP and others).
  - Hosting for the built SPA.
- Web UI (Vite, React, TS, Tailwind) in the approved brand (navy #101827, teal #39D6C5, electric blue #60A5FA, Inter self-hosted, an original two-arrow logo and favicon):
  - A universal four-step flow driven by the registry, with settings forms generated from JSON Schema.
  - Batch jobs, real progress, verified downloads.
  - History and a Privacy & engines page.
  - Keyboard-accessible, responsive, no third-party requests.
- Tests: 28 server API tests, 14 Vitest and 12 Playwright end-to-end tests. CI extended to the web build, unit tests and e2e.
- `docs/api/README.md`; ADR-011, ADR-012 and ADR-013.

### Changed
- The core accepts unrecognised content (`bin`) only for wildcard operations such as packing into an archive.
- Ruff line length set to 140. The codebase is lint-clean.


### Added (M1, core foundation, 2026-11-25)
- `openconvert-core` package: format detection, option validation, policy, sandbox, Python worker, registry, runner and the `openconvert` CLI.
- Engine adapters: Pillow, FFmpeg (requires 6.0 or newer), pypdf and the stdlib archive modules. Every output is independently verified before delivery.
- Test suite: 161 tests (unit, engine, security, in-process, CLI) with 92% coverage.
- CI workflow for Ubuntu, Windows and macOS (not yet run).
- `LICENSE`: AGPL-3.0-or-later, approved by the founder.

### Changed
- ADR-001, 002, 003 and 006 accepted. ADR-007 is enforced in code.
- The spike now resolves FFmpeg 7.1, and the matrix passes 39/39. KI-001 is resolved.

### Phase 1 (2026-11-24)
- Phase 1 research: FreeConvert public feature inventory, workflow and network analysis, frontend observations, category analysis, open-source engine research, licensing matrix and competitive gap analysis.
- Architecture proposal: system and deployment architecture, conversion engine design, tool registry, data storage, security and privacy model, ADRs 001–010.
- Planning: product requirements, roadmap (M1–M6), testing strategy, risks and limitations.
- `spikes/engine_verification.py`: a real-engine verification spike (38 of 39 checks pass; one known FFmpeg 4.2.2 issue).
- Root files: README, CONTRIBUTING, SECURITY, LICENSE-RECOMMENDATION, PROJECT_STATUS, ROADMAP.
