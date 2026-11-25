# Project Status

**Phase:** 1 (research and architecture) is complete, apart from the gaps listed below. **Waiting on:** founder approval to start Phase 2 / M1.
**Updated:** 2026-11-25

## Completed research
- FreeConvert navigation inventory: the full main menu, extracted programmatically. **CONFIRMED**
- Pricing and limits as publicly stated. **CONFIRMED**
- Public API model: jobs and tasks, two-step upload, webhooks, Socket.IO, error codes. **CONFIRMED** from the docs.
- Frontend stack: Nuxt 2 and Vue 2.7.15, with third-party scripts inventoried. **CONFIRMED**
- One live black-box conversion (PNG→JPG) observed through to "Done". **CONFIRMED**
- Engine spike: 38 of 39 real conversions verified (Pillow, FFmpeg, pypdf, stdlib archives).

## Incomplete research / UNKNOWN
- Output-format lists and advanced settings for the video, audio, document, e-book and archive converters.
- The website's own upload and progress requests (the capture was lost, then stopped by the founder).
- Error states, large-file behaviour and batch behaviour on FreeConvert.
- LibreOffice, Ghostscript, qpdf, libvips, Calibre, Tesseract and 7-Zip have not been run (not installed, and the Docker daemon was off).

## Decisions awaiting founder
1. ADR-002: a Vite + React SPA instead of Next.js.
2. ADR-006: AGPL-3.0-or-later as the licence.
3. ADR-010: codec and patent policy for shipped binaries (needs legal input).
4. Trademark and domain checks for "OpenConvert".

## Known issues
- KI-001: FFmpeg 4.2.2 produces HEVC/MKV output with non-monotonic DTS. Decision: pin a modern FFmpeg.
- KI-002: pypdf AES needs `cryptography`.

## Next action
M1, the core foundation. See docs/planning/implementation-roadmap.md.
