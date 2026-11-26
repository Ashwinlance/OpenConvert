# Changelog

All notable changes are recorded in this file. The format follows Keep a Changelog.

## [Unreleased]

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
