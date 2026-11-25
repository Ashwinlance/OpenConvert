# Changelog

All notable changes are recorded in this file. The format follows Keep a Changelog.

## [Unreleased]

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
