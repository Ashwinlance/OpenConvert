# Product Requirements — OpenConvert v1

**Tagline:** Your files. Your tools. Your control.

## Users
1. Privacy-conscious individuals converting personal files (desktop, offline).
2. Teams/organisations that must keep files on their own infrastructure (self-host).
3. Casual users on a public instance (web).
4. Developers automating conversions (same REST API everywhere, free).

## Functional requirements (v1.0)

| ID | Requirement | Acceptance |
|---|---|---|
| FR-1 | Universal workflow: add files (picker, drag-drop, paste) → detected format shown → choose output/tool → settings → convert → real progress → verified output → download/save | e2e test per category |
| FR-2 | Batch: any number of files, per-file or "apply to all" settings, queue view, cancel, retry | e2e with 50 files |
| FR-3 | Image: convert JPG/PNG/WebP/AVIF/GIF/TIFF/BMP/ICO(/HEIC/SVG in v1.1); resize, quality, background colour for alpha, auto-orient, strip metadata | engine matrix |
| FR-4 | Audio: MP3/WAV/FLAC/OGG/M4A/Opus; bitrate, sample rate, channels, normalise, trim | engine matrix |
| FR-5 | Video: MP4/WebM/MKV/MOV/AVI/GIF; codec, CRF/bitrate, resolution, fps, trim, crop, audio extract, compress | engine matrix |
| FR-6 | PDF: merge, split, rotate, extract/remove pages, protect/unlock (with password), images↔PDF, compress | engine matrix |
| FR-7 | Documents: office ↔ PDF via LibreOffice (self-host/desktop with engine present) | engine matrix |
| FR-8 | E-books: EPUB/MOBI/AZW3/PDF via Calibre (when present) | engine matrix |
| FR-9 | Archives: ZIP/TAR/GZ/7Z convert & extract with bomb/traversal protection | security tests |
| FR-10 | Metadata inspection panel (format, dims, duration, codecs, pages) | unit |
| FR-11 | History (local/ per account), presets save/apply | e2e |
| FR-12 | REST API + OpenAPI docs + tokens, identical in all modes | contract tests |
| FR-13 | Admin policy: limits, retention, engines status | integration |

## Non-functional

- No third-party trackers; no feature tiers; no mandatory network.
- Accessibility WCAG 2.2 AA; keyboard-only flow; reduced-motion support.
- Performance: UI TTI < 1.5 s on mid-range laptop; image conversions < 1 s for 12 MP JPG→WebP on 4-core CPU (to be benchmarked).
- Reliability: no task ends `COMPLETED` without verification.
- i18n-ready strings (English first).

## Out of scope for v1
RAR creation (proprietary), DRM removal, AI editing, e-signature, cloud-drive integrations, HTML→PDF/screenshots.
