# Project Status

**Phase:** M4 (desktop app) is **complete for Windows and verified on the installed app**. **Next:** M5 (format breadth) and M6 (hardening, release readiness).
**Updated:** 2026-11-26

## Founder decisions
| Decision | Status |
|---|---|
| ADR-002 Vite + React SPA | Approved, implemented (M2) |
| ADR-006 AGPL-3.0-or-later | Approved, `LICENSE` added |
| ADR-010 Codec and patent policy for **shipped binaries and images** | **Open: needs legal input before publishing any image or installer** |
| Trademark and domain check for "OpenConvert" | **Open**, founder action |
| Public GitHub publication | Not requested yet. Everything is committed locally |

## Delivered
| Milestone | Delivered | Evidence |
|---|---|---|
| Phase 1 | Research, architecture, licences, engine spike | `docs/research`, `docs/architecture` |
| M1 | Core: detection, registry, sandbox, runner, CLI | `m1-test-report.md` |
| M2 | HTTP server, SQLite queue, SSE, signed downloads, branded web UI | `m2-test-report.md` |
| M3 | **11 engines** in a Docker image, Compose stack (API + isolated workers), PostgreSQL option, heartbeat/crash recovery, offline wheelhouse build | `m3-test-report.md`: **227 passed in-container**, 6/6 on PostgreSQL, smoke tests 6/6 on SQLite and on PostgreSQL with 3 workers, isolation probes, SIGKILL recovery |
| M4 | **Windows desktop app**: Tauri shell, frozen server sidecar, per-launch token, offline. NSIS installer (47 MB) | `m4-test-report.md`: 13/13 installed-app checks, 12/12 e2e on the frozen server, network audit clean |

## What OpenConvert can do now (verified with real engines)
- **Images:** JPG, PNG, WebP, AVIF, GIF, BMP, TIFF, ICO. Resize, compress, strip metadata, animation; images → PDF.
- **Audio and video:** MP4, MOV, MKV, WebM, AVI, GIF; MP3, WAV, FLAC, OGG, Opus, M4A, AAC. Compress, trim, normalise; real progress.
- **PDF:** merge, split, rotate, extract and remove pages, protect and unlock, **compress** (Ghostscript), **repair** (qpdf), **PDF → PNG/JPG** (PDFium), **OCR** (searchable PDFs).
- **Documents:** Word, Excel, PowerPoint (modern and 97-2003), ODF, RTF, TXT, CSV ↔ each other and PDF (LibreOffice).
- **E-books:** EPUB, MOBI, AZW3, FB2 ↔ each other, plus PDF, DOCX and TXT (Calibre; never DRM).
- **Archives:** ZIP, TAR, TAR.GZ, 7z (create and extract), RAR (extract only), password-protected ZIP and 7z.

## Verified vs not verified
| Item | Status |
|---|---|
| All engines plus the full suite inside the image | CONFIRMED (227 passed) |
| Worker isolation (no egress, read-only, no capabilities, cgroups) | CONFIRMED by in-container probes |
| Multi-worker on PostgreSQL, crash recovery | CONFIRMED (12-claimer race, 10/10/10 split, SIGKILL recovered) |
| RAR extraction with a real RAR file | **Not tested.** No open-source RAR creator; needs a CC0 sample |
| CI (GitHub Actions) | Written, **not run** (repository not pushed) |
| arm64 image, macOS desktop | Not done |
| Load testing beyond the 30-job burst | Not done (M6) |
| Light theme, screen-reader pass | Not done |

## Known issues
- ~~KI-003~~ **Resolved (M4):** suspended start, then Job assignment, then resume.
- KI-006 ~~SQLite single-node only~~. **Resolved:** a PostgreSQL store exists, and SQLite claims are atomic across processes on one host.
- KI-007 Recovery after a hard worker crash takes about 3.5 minutes with the defaults (120 s staleness plus a 60 s janitor interval). Graceful stops re-queue immediately.
- KI-008 On bare-metal Linux without containers, per-task *resident* memory is not hard-capped (ADR-016). In Docker the cgroup caps it.
- KI-009 Building inside Docker needs the host wheelhouse step (ADR-014). npm inside Docker was unreliable on this machine.
- KI-010 The image is 2.9 GB (LibreOffice and Calibre). `INCLUDE_CALIBRE=0` saves about 600 MB.

## Known issues added in M4
- KI-011 Desktop bundles only the light engines. Heavy ones are used if installed; there is no first-use downloader yet.
- KI-012 The frozen desktop build starts about 1 s slower per task (worker re-entry).
- KI-013 The installer is not code-signed (SmartScreen warning). There is no auto-update. Both need a certificate and a founder decision.
- KI-014 macOS and Linux desktop builds are not produced or verified.
- KI-015 A run with networking physically blocked was not performed (needs admin). It is covered by the connection audit instead.

## Next action
M5 (format breadth: HEIC, RAW, SVG, more documents) or M6 (load and performance tests, dependency and licence audit with an SBOM, release-readiness report). Both are founder's choice.

## M4: planned vs delivered
| Planned | Status |
|---|---|
| Tauri 2 shell + frozen server sidecar on loopback with a per-launch token | **Delivered and verified** |
| Offline operation | **Delivered**. Verified by a connection audit, not by a run with networking physically blocked (KI-015) |
| Close KI-003 | **Delivered** |
| Platform packaging | **Windows NSIS installer delivered**. macOS/Linux not built (KI-014) |
| Native file dialogs; saving output next to the input | **Not done**: the app uses the web file picker, and results go to Downloads |
| Download heavy engines on first use | **Not done**: they are used if already installed (KI-011) |
