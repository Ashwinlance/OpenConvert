# Project Status

**Phase:** M2 (server API and web UI) is **complete and verified on Windows 11**. **Next:** M3, self-hosted Docker deployment with sandboxed workers and the remaining engines.
**Updated:** 2026-11-25

## Founder decisions
| Decision | Status |
|---|---|
| ADR-002 Vite + React SPA | Approved 2026-11-25, implemented in M2 |
| ADR-006 AGPL-3.0-or-later | Approved 2026-11-25, `LICENSE` added |
| ADR-010 Codec and patent policy for shipped binaries | **Open**, needs legal input before any binary release |
| Trademark and domain check for "OpenConvert" | **Open**, founder action |
| Public GitHub publication | **Not requested yet.** Everything is committed locally only |

## Delivered so far (evidence in docs/testing/)
| Milestone | Delivered | Evidence |
|---|---|---|
| Phase 1 | Research, architecture, licence analysis, engine spike | `docs/research`, `docs/architecture`, spike 39/39 |
| M1 | `openconvert-core`: detection, registry, sandbox, runner, CLI. Pillow, FFmpeg, pypdf and archive engines | `m1-test-report.md` |
| M2 | `openconvert-server`: uploads, SQLite-backed queue, SSE, signed downloads, janitor, sessions, CSRF, token mode, rate limits. **Web UI** in the brand, with the registry-driven four-step flow, batch, history and privacy page | `m2-test-report.md`: **189 Python tests (91% coverage), 14 Vitest, 12 Playwright end-to-end**, lint clean |

## Verified vs not verified
| Item | Status |
|---|---|
| Core, server and web UI on Windows 11 (Chromium desktop and phone viewport) | CONFIRMED by tests and a visual check |
| Linux and macOS (POSIX sandbox, CI matrix) | Code and workflow written, **not run** (repo not pushed) |
| Light theme | Tokens exist, **not visually checked** |
| Screen-reader testing with assistive technology | **Not done**. Semantics and keyboard use are tested |
| Load and performance testing | **Not done**, planned for M6 |
| LibreOffice, Ghostscript, qpdf, libvips, Calibre, Tesseract, 7-Zip | Not installed on this host, planned for M3 Docker image |

## Known issues
- KI-002 pypdf AES needs `cryptography`. It is a hard dependency.
- KI-003 There is a short unconfined window between process start and Job Object assignment on Windows. Fix planned with M4 (suspended creation).
- KI-004 Encrypted ZIP, 7z and RAR input are not supported yet (M3).
- KI-005 PDF → image is not available yet (needs PDFium, M3/M5).
- KI-006 The SQLite store is single-node. Multi-node needs the PostgreSQL store (M3, ADR-011).

## Next action: M3, self-hosting
- Docker images: a server image plus a sandboxed worker image with no network, a read-only root filesystem, dropped capabilities and cgroup limits.
- Pinned engines in the image: LibreOffice, Ghostscript and qpdf, libvips, Calibre, Tesseract, 7-Zip and libarchive.
- Adapters for those engines.
- PostgreSQL store option, and an admin policy page.
- A clean-machine `docker compose up` test.

**Prerequisite:** Docker Desktop's engine must be running on this machine. It was off in Phase 1.
