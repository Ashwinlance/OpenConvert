# Open-Source Engine Research

**Verified** = executed on this machine (Windows 11, Python 3.12.1) by `spikes/engine_verification.py`; raw results in `docs/testing/results/engine-verification.json`.
**Documented** = from the project's own documentation / general knowledge; must be verified in Phase 2 before any claim of support.

Engines not installed here (LibreOffice, Ghostscript, qpdf, Poppler, libvips, ImageMagick, 7-Zip, Calibre, Tesseract) could not be executed: Docker Desktop is installed but its daemon was not running, and installing system software was out of Phase 1 scope. This is a recorded limitation, not a skipped task.

## Summary recommendation

| Category | Primary engine | Secondary / fallback | Rejected or deferred |
|---|---|---|---|
| Raster images | **Pillow** (HPND/MIT-CMU) | **libvips** via pyvips (LGPL-2.1+) for very large images / throughput | ImageMagick as default (large attack surface, history of critical CVEs; keep optional behind strict `policy.xml`) |
| HEIC/HEIF | **pillow-heif** / libheif (LGPL-3.0) | — | Patent exposure for HEVC decoding (see licensing) |
| Camera RAW | **rawpy / LibRaw** (MIT / LGPL-2.1 or CDDL-1.0) | — | dcraw (unmaintained) |
| SVG → raster | **resvg** (Apache-2.0/MIT) | librsvg (LGPL) | Inkscape (heavy) |
| Raster → SVG | **vtracer** (MIT) | potrace (GPL-2.0) | — |
| Video / audio | **FFmpeg** (LGPL-2.1+, GPL with x264/x265) | — | SoX (last release 2015; FFmpeg covers needs) |
| PDF structure | **pypdf** (BSD-3) | **qpdf** (Apache-2.0) for repair/linearize | PyMuPDF (AGPL-3.0 or commercial — only if project is AGPL) |
| PDF render | **pypdfium2** / PDFium (Apache-2.0 / BSD-3) | Poppler `pdftoppm` (GPL) | — |
| PDF compression | **Ghostscript** (AGPL-3.0) — best quality | qpdf + per-image recompression (permissive, weaker) | — |
| Office documents | **LibreOffice headless** (MPL-2.0) | Pandoc (GPL-2.0+) for markup formats | Cloud APIs (forbidden by principles) |
| PDF → DOCX | LibreOffice (import PDF as Draw; poor reflow) | pdf2docx (MIT, but depends on PyMuPDF AGPL) | — (quality gap is a known risk) |
| E-books | **Calibre `ebook-convert`** (GPL-3.0) | Pandoc (EPUB out) | DRM removal — never |
| Archives | **libarchive** (BSD-2) via `libarchive-c` / Python stdlib | 7-Zip CLI (LGPL-2.1 + unRAR restriction) | RAR *creation* (proprietary format, impossible to offer legally with OSS) |
| OCR | **Tesseract** (Apache-2.0) + **OCRmyPDF** (MPL-2.0) | — | — |
| HTML→PDF | Playwright/Chromium (Apache-2.0 / BSD) | WeasyPrint (BSD-3) — no JS, safer | Deferred (SSRF risk) |

## Engine details

### FFmpeg — VERIFIED
- Build tested: `imageio-ffmpeg 0.5.1` ships FFmpeg **4.2.2 (2019)**, configured `--enable-gpl --enable-version3` with libx264, libx265, libvpx, libaom, libopus, libvorbis, libmp3lame, libwebp → this binary is **GPLv3**.
- Executed: 720p H.264/AAC generation; →WebM (VP9/Opus), →MKV (HEVC), →MOV (stream copy), →AVI (MPEG-4/MP3), CRF+scale compression (3,371,506 → 338,685 bytes), fps change, trim (2.5 s exact), palette GIF, audio extraction to MP3/WAV/FLAC/Vorbis/AAC/Opus, EBU R128 loudnorm, corrupted input rejected with non-zero exit and no output.
- Failure found: HEVC-in-MKV output decoded with *"non monotonically increasing dts"* on 4.2.2. An earlier run that resolved a newer FFmpeg 9.0.2 build passed the same case. **Decision: pin a modern FFmpeg (≥ 7.x LTS line) in every distribution; never ship 4.2.2.**
- Progress: `-progress pipe:1` gives machine-readable `out_time_us` → real percentage (no fake progress).
- Security: large C parser surface, regular CVEs → run in sandbox, `-protocol_whitelist file,pipe` to block network/`concat` tricks in crafted playlists (HLS/concat SSRF is a known class).
- OS: Windows/Linux/macOS; containers: yes.

### Pillow — VERIFIED
- Pillow 13.0.0 on this host with WebP, AVIF, JPEG, zlib, libtiff, freetype, lcms2, JPEG 2000.
- Executed PNG→JPG/WebP/TIFF/BMP/GIF/ICO/AVIF with reopen verification, alpha flattening for JPG/BMP, JPEG quality control, aspect-preserving resize, EXIF strip, images→multi-page PDF.
- Decompression-bomb guard: warning above `MAX_IMAGE_PIXELS`, **error above 2×** — verified by lowering the limit; production must set the limit from config and treat the warning as an error.

### pypdf — VERIFIED
- pypdf 5.1.0: merge, split, rotate, page extraction, AES-256 encrypt + decrypt. **AES requires the `cryptography` package** (failed without it; passed after installing cryptography 44.0.0).
- Pure Python → no native parser crashes, but slow on huge PDFs; set page/size limits.

### Python stdlib zipfile/tarfile — VERIFIED
- ZIP→TAR.GZ conversion; detection of `../../` member names before extraction; detection of a 1029× compression ratio (50 MB of zeros) from headers without extracting.
- `tarfile` must use `filter="data"` (Python ≥ 3.12) to block links/devices/absolute paths.

### Documented only (verify in Phase 2, Docker image)
| Engine | Formats / ops | Resource profile | Security notes |
|---|---|---|---|
| LibreOffice 24.x+ headless | DOC/DOCX/ODT/RTF/TXT/XLS/XLSX/ODS/CSV/PPT/PPTX/ODP → PDF and between office formats | 200–500 MB RSS per instance; slow cold start (~2–5 s) | Disable macros; unique `-env:UserInstallation` per job; no network; one process per job (not thread-safe) |
| Ghostscript 10.x | PDF/PS/EPS compress, PDF→image, grayscale | CPU-heavy | Frequent critical CVEs (e.g. CVE-2023-36664, CVE-2024-29510); always `-dSAFER`; sandbox mandatory |
| qpdf 11+ | repair, linearize, encrypt/decrypt, split/merge | light | good track record |
| libvips 8.15+ | most raster formats, streaming, low memory | 5–10× less memory than ImageMagick for large images (project benchmarks) | — |
| Calibre 7+ | EPUB, MOBI, AZW3, PDF, DOCX, FB2, TXT… | heavy (Qt); ~300 MB install | Runs embedded code paths for some formats; sandbox |
| Tesseract 5 | OCR 100+ languages | CPU-heavy | — |
| 7-Zip 24+ | 7z/zip/tar/gz/xz create; RAR extract | light | historic CVEs in RAR/other parsers; sandbox |
| libarchive 3.7+ | read/write tar, zip, 7z, cpio, iso; read RAR4/RAR5 (partial) | light | maintained by FreeBSD community |

## Next verification step

Build `infrastructure/docker/engines.Dockerfile` (Debian stable + pinned engines) and extend the spike into `tests/engines/` so every row above moves from *documented* to *verified* on Linux, Windows, macOS CI runners.
