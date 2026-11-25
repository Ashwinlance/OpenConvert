# Project Status

**Phase:** M3 (self-hosting and the remaining engines) is **complete and verified** in Docker (Linux) and on Windows 11. **Next:** M4, the Tauri desktop app with offline operation.
**Updated:** 2026-11-25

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
- KI-003 Windows: there is a short unconfined window before Job Object assignment (M4).
- KI-006 ~~SQLite single-node only~~. **Resolved:** a PostgreSQL store exists, and SQLite claims are atomic across processes on one host.
- KI-007 Recovery after a hard worker crash takes about 3.5 minutes with the defaults (120 s staleness plus a 60 s janitor interval). Graceful stops re-queue immediately.
- KI-008 On bare-metal Linux without containers, per-task *resident* memory is not hard-capped (ADR-016). In Docker the cgroup caps it.
- KI-009 Building inside Docker needs the host wheelhouse step (ADR-014). npm inside Docker was unreliable on this machine.
- KI-010 The image is 2.9 GB (LibreOffice and Calibre). `INCLUDE_CALIBRE=0` saves about 600 MB.

## Next action: M4, desktop
- Tauri 2 shell.
- The Python server frozen as a sidecar on `127.0.0.1` with a per-launch token (token mode already exists).
- Native file dialogs, writing output next to the input.
- Engine provisioning: bundle the light engines, detect or download the heavy ones once.
- An offline test with the network disabled.
- Close KI-003 (suspended-process creation on Windows).
