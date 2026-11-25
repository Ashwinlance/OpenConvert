# Licensing Matrix

> Not legal advice. Items marked ⚠ need review by a lawyer before public commercial launch.

## 1. Engine licences

| Engine | Licence | How OpenConvert uses it | Redistribution obligations | Flags |
|---|---|---|---|---|
| FFmpeg (LGPL build) | LGPL-2.1+ | separate executable | ship source offer / link to exact source; keep notices | — |
| FFmpeg (GPL build: x264/x265) | **GPL-2.0+/GPL-3.0** | separate executable | ship complete corresponding source for the binary we distribute | ⚠ H.264/HEVC/AAC **patents** (Via LA, Access Advance) — distribution in some jurisdictions may need licences; AV1/VP9/Opus are royalty-free |
| FFmpeg `--enable-nonfree` (fdk-aac) | non-redistributable | **never ship** | — | hard rule |
| Pillow | HPND (MIT-CMU) | Python import | notice | — |
| pypdf | BSD-3-Clause | import | notice | — |
| cryptography | Apache-2.0 / BSD-3 | import | notice | — |
| libvips / pyvips | LGPL-2.1+ / MIT | dynamic lib | allow relinking; source offer for libvips | — |
| libheif / pillow-heif | LGPL-3.0 / BSD-3 | dynamic lib | LGPL relink + source | ⚠ HEVC patents |
| LibRaw / rawpy | LGPL-2.1 or CDDL-1.0 / MIT | dynamic lib | — | — |
| ImageMagick | ImageMagick License (Apache-2.0-style) | executable (optional) | notice | — |
| resvg | Apache-2.0 / MIT | executable or lib | notice | — |
| vtracer / potrace | MIT / GPL-2.0 | executable | potrace: GPL source | — |
| qpdf | Apache-2.0 | executable | notice | — |
| Ghostscript | **AGPL-3.0** (or commercial from Artifex) | executable | full source of shipped gs; AGPL network clause applies to **modified** gs offered over a network | ⚠ choose licence path consciously |
| PDFium / pypdfium2 | BSD-3 / Apache-2.0 | lib | notice | — |
| Poppler | GPL-2.0/3.0 | executable | GPL source | — |
| PyMuPDF / MuPDF | **AGPL-3.0** or commercial | import (in-process!) | In-process import makes the combined program AGPL | only acceptable if OpenConvert is AGPL |
| LibreOffice | MPL-2.0 (+ LGPLv3 parts) | executable | file-level source for modified files | — |
| Pandoc | GPL-2.0+ | executable | GPL source | — |
| Calibre | GPL-3.0 | executable | GPL source | — |
| 7-Zip | LGPL-2.1 + BSD + **unRAR restriction** | executable | unRAR code may not be used to recreate RAR compression | RAR create impossible |
| libarchive | BSD-2 | lib | notice | — |
| Tesseract / OCRmyPDF | Apache-2.0 / MPL-2.0 | executable | notice | OCRmyPDF depends on Ghostscript |
| Tauri | MIT / Apache-2.0 | framework | notice | — |
| FastAPI / Starlette / Pydantic / SQLAlchemy | MIT | import | notice | — |
| React / Vite / Tailwind / Radix UI | MIT | bundle | notice | — |

## 2. Key questions

**Does calling an engine as a subprocess make our code GPL/AGPL?** Generally no — separate programs communicating via command line/pipes are commonly treated as *aggregation* (FSF GPL FAQ: "mere aggregation"). **But** whenever we *ship* those binaries (desktop installer, Docker image), we must honour each binary's own licence (source availability, notices). ⚠ Confirm for the desktop bundle.

**Static vs dynamic linking.** LGPL libraries (libvips, libheif) must be *replaceable* by the user → ship as dynamic libraries, never statically link into a closed binary. Python wheels already ship shared libs.

**Codec patents.** Copyright licence ≠ patent licence. H.264, HEVC and AAC encoders/decoders may require patent licences for distribution in some jurisdictions. Mitigation options: (a) default to royalty-free codecs (AV1, VP9, Opus, FLAC) in shipped builds, (b) use OS-provided codecs on desktop (Media Foundation / VideoToolbox) where possible, (c) let self-hosters supply their own FFmpeg. ⚠ Founder/legal decision before public binaries.

**DRM.** No DRM circumvention (Kindle KFX/AZW DRM, protected PDFs without password). "Unlock PDF" only with the user-supplied password.

## 3. Project licence options

| Option | Pros | Cons | Compatible with in-process AGPL libs (PyMuPDF)? |
|---|---|---|---|
| Apache-2.0 | maximum adoption, patent grant | anyone can run a closed hosted fork with premium tiers — conflicts with the "no paywall" mission | No |
| MPL-2.0 | file-level copyleft, business-friendly | weak protection for hosted forks | No |
| GPL-3.0-or-later | strong copyleft for distributed copies | SaaS loophole: hosted modified forks need not share source | No (AGPL code can be combined, but the AGPL part keeps its terms) |
| **AGPL-3.0-or-later** | closes SaaS loophole; matches Ghostscript/PyMuPDF; protects the "everyone gets every feature" promise | some companies forbid AGPL; contributors must accept it | **Yes** |

**Recommendation: AGPL-3.0-or-later** for OpenConvert's own code, with a DCO (Developer Certificate of Origin) rather than a CLA. Details and rationale: `/LICENSE-RECOMMENDATION.md`. ⚠ Founder approval required; the `LICENSE` file is intentionally **not** added until then.

## 4. Shipping the Docker image (M3, verified contents)
The `openconvert` image bundles Debian 13 packages: FFmpeg 7.1 (**GPL** build: x264/x265), Ghostscript 10.05 (**AGPL-3.0**), Calibre 8.5 (**GPL-3.0**), LibreOffice 25.2 (MPL-2.0), qpdf (Apache-2.0), Tesseract/OCRmyPDF (Apache/MPL), 7-Zip 25.01 (LGPL + **unRAR restriction**: RAR *extraction* only, which is what we offer), plus Python wheels (permissive, and psycopg LGPL-3.0).
- **Running** the image creates no distribution obligations. **Publishing** it (e.g. on a registry) does: accompany it with a written source offer or a pointer to the exact Debian source packages (`apt-get source`), and keep the OpenConvert source available (AGPL).
- Codec patents (ADR-010) also apply to a published image, because it contains H.264/HEVC/AAC encoders. ⚠ Still open for legal review before any public image.
