# Implementation Roadmap

Each milestone ends with: tests green in CI on Linux + Windows (+ macOS where relevant), real-file verification, updated PROJECT_STATUS / CHANGELOG, milestone report.

| # | Milestone | Scope | Exit criteria |
|---|---|---|---|
| **M1** | **Core foundation (next)** | `packages/core`: format sniffing, registry loader, adapter protocol, job/task model, local runner with timeouts/limits, verification; adapters: Pillow, FFmpeg (pinned build), pypdf, stdlib archives; CLI `openconvert convert in.png --to webp`; pytest suite incl. security cases | spike matrix re-run as tests, 0 failures with pinned FFmpeg; argv-only lint rule; coverage ≥ 85 % on core |
| M2 | Server + web UI | FastAPI API (`/tools`, `/jobs`, uploads, SSE progress, downloads), SQLite, retention janitor; Vite SPA with brand design system, universal workflow, batch queue | Playwright e2e for image/audio/video/PDF flows; API contract tests |
| M3 | Self-host | Docker images (server, worker with engines: LibreOffice, Ghostscript/qpdf, libvips, Calibre, Tesseract, 7-Zip/libarchive), Compose, sandboxed workers, Postgres option, admin policy | clean-machine `docker compose up` test; security suite (bombs, traversal, SSRF, injection) passes |
| M4 | Desktop | Tauri 2 shell, PyInstaller sidecar, local token auth, native file dialogs, engine provisioning, offline test (network disabled) | installers for Win/macOS/Linux built in CI; offline e2e passes |
| M5 | Breadth | HEIC/AVIF/JXL, RAW, SVG both ways, documents/e-books, OCR, presets, history | engine matrix extended; per-format golden tests |
| M6 | Hardening & release | perf benchmarks, load tests, dependency/licence audit, SBOM, docs, release-readiness report | founder approval for public release |

## Founder decision gates
1. Architecture (ADR-002 SPA, ADR-003 queue) — **before M1 code lands in final layout**.
2. Licence (ADR-006) — before public repo.
3. Codec/patent policy (ADR-010) — before shipping binaries.
4. Public GitHub publication & release.
