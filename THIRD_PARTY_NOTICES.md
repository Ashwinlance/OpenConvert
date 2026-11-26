# Third-party notices: OpenConvert 0.1.0

OpenConvert is licensed under **AGPL-3.0-or-later** (see `LICENSE`). It includes, bundles or runs the third-party software listed below, under their own licences.

> This file is an engineering inventory produced from the actual builds. **It is not legal advice and not a statement of compliance.** Items marked ⚖ need review by a qualified lawyer before public distribution (see `docs/release/LICENSING-REVIEW.md`).

## 1. Windows desktop app (`OpenConvert_0.1.0_x64-setup.exe`)

The full machine-generated list of **280 components** with versions and declared licences is in `docs/release/inventory/desktop-components.md` (and `.json`). The installer ships the corresponding licence files under `licenses\` in the install folder, together with this file and `SOURCE-OFFER.txt`.

| Component | Version | Licence | Notes |
|---|---|---|---|
| **FFmpeg** (gyan.dev "essentials" build via imageio-ffmpeg 0.6.0) | 7.1 | **GPL-3.0-or-later** (`--enable-gpl --enable-version3`) | ⚖ Statically links x264, x265, libaom, dav1d, SVT-AV1, libvpx, LAME, Opus, Vorbis, GnuTLS and others (full list in `licenses/ffmpeg/BUILD-CONFIGURATION.txt`). Corresponding Source must be offered: see `SOURCE-OFFER.txt`. ⚖ H.264/HEVC/AAC patent questions (ADR-010) |
| CPython runtime | 3.12.1 | PSF-2.0 | Bundles OpenSSL (Apache-2.0), SQLite (public domain), libffi, zlib, bzip2, xz, expat |
| PyInstaller bootloader | 6.22.2 | GPL-2.0-or-later WITH Bootloader exception | The exception permits distribution with non-GPL programs |
| Python packages (25): Pillow, pypdf, pypdfium2 (+ PDFium), cryptography, FastAPI, Starlette, Pydantic, uvicorn and others | see inventory | MIT, BSD, Apache-2.0, HPND, PSF | PDFium's own third-party licences ship with pypdfium2 |
| Rust crates (245) for the Tauri 2 shell | see inventory | mostly MIT / Apache-2.0; **MPL-2.0** (cssparser, cssparser-macros, dtoa-short, option-ext, selectors); **Unicode-3.0** (ICU4X crates); BSD-3, Zlib, Unlicense | MPL-2.0 files are unmodified; source on crates.io |
| Web UI: React, React DOM, scheduler, loose-envify, js-tokens | 18.3.1 … | MIT | |
| Inter font (@fontsource-variable/inter) | 5.1.0 | **OFL-1.1** | The font may be bundled; it may not be sold on its own |
| NSIS installer stub + nsis_tauri_utils | 3.08 / 0.4.1 | NSIS: zlib/libpng and others (see `licenses/nsis/NSIS-COPYING.txt`); plugin: MIT OR Apache-2.0 | |
| Microsoft Edge WebView2 Runtime | system | Microsoft licence | **Not bundled**: part of Windows |

**Engines used if installed on the PC (not distributed with the app):** LibreOffice (MPL-2.0), Ghostscript (AGPL-3.0), qpdf (Apache-2.0), Calibre (GPL-3.0), Tesseract (Apache-2.0) / OCRmyPDF (MPL-2.0), 7-Zip (LGPL-2.1 with the unRAR restriction).

**Components whose package contains no licence file** (inventory lists them; the licence text must be added from upstream before release): alloc-stdlib 0.3.0 (BSD-3-Clause), selectors 0.38.0 (MPL-2.0), webview2-com / webview2-com-macros / webview2-com-sys (MIT). See `docs/release/inventory/desktop-components.md`.

## 2. Docker image (`openconvert:<tag>`, self-hosting)

| Layer | Inventory | Licence texts |
|---|---|---|
| Debian 13 "trixie" packages (643), including FFmpeg **7.1.5** (`--enable-gpl`, x264, x265, so **GPL-2.0-or-later**), Ghostscript 10.05.1 (**AGPL-3.0**), Calibre 8.5.0 (**GPL-3.0**), LibreOffice 25.2.3 (MPL-2.0), qpdf 12.2.0, Tesseract 5.5.0, OCRmyPDF 16.7.0, 7-Zip 25.01 (DFSG build, **no RAR codec**) | `docs/release/inventory/docker-debian-packages.tsv` | Inside the image: `/usr/share/doc/<package>/copyright` (Debian policy). Source: `apt-get source <package>` / snapshot.debian.org |
| Python distributions (23) | `docs/release/inventory/docker-python-packages.tsv` | In each distribution's `*.dist-info` |
| Base image `python:3.12-slim-trixie` | Docker Official Image | PSF-2.0 + Debian |

⚖ Publishing the image means redistributing GPL/AGPL binaries: accompany it with source availability (Debian source packages for the exact versions).

## 3. Source repository only (not shipped in binaries)
- `tests/fixtures/rar/*.rar`: libarchive v3.7.7 test fixtures, BSD-2-Clause (`tests/fixtures/rar/COPYING.libarchive`, `PROVENANCE.md`).
- Development and test tools (pytest, Playwright, Vite, Tailwind, Ruff and others): MIT/Apache/BSD; not distributed.
