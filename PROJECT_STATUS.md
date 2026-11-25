# Project Status

**Phase:** M1 (core foundation) is **complete and verified on Windows 11**. **Next:** M2, the server API and web UI.
**Updated:** 2026-11-25

## Founder decisions
| Decision | Status |
|---|---|
| ADR-002 Vite + React SPA (instead of Next.js) | **Approved** 2026-11-25 |
| ADR-006 Licence AGPL-3.0-or-later | **Approved** 2026-11-25. `LICENSE` added |
| ADR-010 Codec and patent policy for shipped binaries | Open, needs legal input before any binary release |
| Trademark and domain check for "OpenConvert" | Open, founder action |

## M1 delivered (evidence: docs/testing/m1-test-report.md)
- `packages/core` (`openconvert-core`):
  - Content-based format detection (31 formats).
  - Typed option validation.
  - Hardware-based policy.
  - OS sandbox: Windows Job Objects and POSIX rlimits, with timeout, memory cap, process-tree kill, cancel and a minimal environment.
  - Python worker subprocess.
  - Capability registry built from engine probes.
  - Job runner with the full state machine and independent output verification.
  - CLI.
- Engines and operations:
  - **Pillow:** convert between JPG, PNG, WebP, AVIF, GIF, BMP, TIFF and ICO; resize; compress; images to PDF.
  - **FFmpeg ≥ 6:** convert between MP4, MOV, MKV, WebM and AVI; to GIF; between MP3, WAV, FLAC, OGG, Opus, M4A and AAC; compress; trim; loudness normalisation; real progress.
  - **pypdf:** merge, split, rotate, extract and remove pages, AES-256 protect and unlock.
  - **stdlib archives:** convert between ZIP, TAR and TAR.GZ; safe extract; pack.
- **Tests: 161 passed, 0 skipped, 92% coverage** (Windows 11, FFmpeg 7.1). Spike matrix: **39/39**.

## Verified vs not verified
| Item | Status |
|---|---|
| Core, all four engines, sandbox on Windows | CONFIRMED by tests |
| POSIX sandbox path (`setrlimit`/`killpg`) | Code written, **not yet run** (no Linux/macOS here) |
| CI workflow (`.github/workflows/ci.yml`) for Ubuntu, Windows and macOS | Written, **not yet run** (repo not pushed; publishing needs founder approval) |
| LibreOffice, Ghostscript, qpdf, libvips, Calibre, Tesseract, 7-Zip | Not installed here, planned for M3 Docker image |

## Known issues
- ~~KI-001~~ **Resolved:** FFmpeg 4.2.2 HEVC/MKV timestamps. Core requires FFmpeg ≥ 6; 7.1 passes.
- KI-002 pypdf AES needs `cryptography`. It is now a hard dependency of `openconvert-core`.
- KI-003 Windows Job Object assignment happens right after process start, leaving a very short unconfined window. A fix needs suspended-process creation (planned for the M4 desktop work).
- KI-004 Encrypted ZIP and 7z/RAR input return `password_required` / unsupported. Planned for M3 with 7-Zip/libarchive.
- KI-005 PDF → image is not available yet (needs PDFium). Planned for M2/M5.

## Next action: M2
FastAPI server (upload streaming, jobs API, SSE progress, signed downloads, retention janitor, SQLite queue) and the Vite + React web UI with the OpenConvert brand system. Exit criteria are in docs/planning/implementation-roadmap.md.
