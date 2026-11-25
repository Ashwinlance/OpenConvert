# Competitive Gap Analysis — FreeConvert vs OpenConvert

## 1. Positioning

| Dimension | FreeConvert (observed) | OpenConvert (planned) |
|---|---|---|
| Processing location | Server-side only (all tests uploaded) — CONFIRMED for web | Local (desktop), self-hosted server, or public web instance — user chooses |
| Offline | No | Yes (desktop) |
| Limits | Commercial: 1 GB free, 20 conversion-minutes/day, 5 min/file, paid tiers up to 20 GB | Hardware/admin policy only; defaults sized to the machine |
| Batch | "100 conversions at a time" on paid plans | No artificial cap; bounded by configurable concurrency and disk |
| Privacy | 8-hour retention; ~20 third-party ad/analytics hosts loaded | No trackers/ads; desktop never uploads; server retention configurable (default 1 h) |
| API | Paid/metered, API keys | Same REST API in every mode, local tokens, no metering |
| Source | Proprietary | Public, AGPL (recommended) |
| Format breadth | Very broad (claims 1500+ pairs, many RAW/legacy formats) | Narrower at launch; grows via registry plugins |
| Cloud import/export | Dropbox, Google Drive, OneDrive, URL, S3 (API) | URL import (SSRF-hardened) later; cloud drives optional plugins |
| AI tools, e-sign, PDF editing | via sister products | Out of scope initially |

## 2. Gap table

| Capability | Open-source path | Difficulty | Security concern | Licence constraint | Phase |
|---|---|---|---|---|---|
| Image convert/resize/compress/strip metadata | Pillow, libvips | Low | decompression bombs | none | 2 |
| HEIC/AVIF/JXL | pillow-heif, Pillow AVIF, libjxl | Med | parser CVEs | ⚠ HEVC patents | 2–3 |
| Camera RAW (40+ variants) | LibRaw | Med | parser CVEs | LGPL | 3 |
| Video/audio convert, compress, trim, crop, GIF | FFmpeg | Med (UX of options) | crafted media, playlist SSRF | ⚠ codec patents, GPL binary | 2 |
| PDF merge/split/rotate/extract/protect/unlock | pypdf, qpdf | Low | malformed PDFs | none | 2 |
| PDF compress (quality comparable to FC) | Ghostscript | Low tech / High legal | gs CVEs | AGPL | 3 |
| PDF→image | pypdfium2 | Low | — | none | 2 |
| Office ↔ PDF | LibreOffice | Med (packaging 300 MB+) | macros, external links | MPL | 3 |
| PDF→Word (good fidelity) | LibreOffice / pdf2docx | **High** (fidelity) | — | pdf2docx→PyMuPDF AGPL | 3 (known quality risk) |
| E-books | Calibre | Med (size) | — | GPL | 3 |
| Archives incl. password ZIP/7z | libarchive, 7-Zip | Med | bombs, traversal, symlinks | unRAR | 3 |
| RAR creation | none legal | — | — | proprietary | **not offered** |
| OCR | Tesseract/OCRmyPDF | Med | — | none | 4 |
| HTML→PDF / screenshots | Chromium | Med | **SSRF**, JS | none | 5 |
| Cloud-drive import | provider SDKs | Med | OAuth tokens | provider ToS | 5 (optional) |

## 3. Where OpenConvert can be better

1. **Offline & private by construction** — desktop mode needs no network after install.
2. **Real progress** — percentage from engine telemetry (FFmpeg `-progress`, page counters), never simulated.
3. **No quotas** — limits are visible, explained, and editable by the owner of the hardware.
4. **Pipelines** — the same job-graph model exposed in UI ("convert → compress → zip") rather than API-only.
5. **Transparent engines** — every result shows which engine/version produced it and the exact options used (reproducible).
6. **Extensibility** — new engines added as adapters + registry entries; community format packs.
7. **Self-host in one command** — `docker compose up`, no outbound calls.
