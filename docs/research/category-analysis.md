# Category Analysis — FreeConvert vs open-source implementation path

For each category: what FreeConvert publicly offers (label), the open-source engine we would use, and whether that path is **locally verified** (executed in `spikes/engine_verification.py`, see `docs/testing/engine-verification.md`) or **documented only**.

| Category | FreeConvert offering | OpenConvert engine path | Verified here? |
|---|---|---|---|
| Image conversion | 500+ formats claimed; JPG/PNG/WebP/AVIF/HEIC/SVG/RAW pages CONFIRMED | Pillow (core raster), libvips (large images, speed), libheif (HEIC/HEIF), LibRaw/rawpy (RAW), resvg (SVG→raster), vtracer/potrace (raster→SVG) | Pillow PNG→JPG/WebP/AVIF/TIFF/BMP/GIF/ICO **PASS**; others documented only |
| Image editing | Resize/crop/rotate/flip/enlarge on sister site; resize/background/compress/orient/strip-metadata options on converters CONFIRMED | Pillow / libvips ops | Resize + EXIF strip **PASS** |
| Image compression | JPEG/PNG/generic compressors CONFIRMED | Pillow quality/optimize, libvips, oxipng/pngquant (licensing: pngquant GPLv3) | JPEG quality sweep **PASS** (88 KB→40 KB→31 KB) |
| Video conversion | MP4/MOV/MKV/WebM/AVI "60+" claimed | FFmpeg (libx264/libx265/libvpx-vp9/libaom/SVT-AV1) | MP4→WebM/MKV/MOV/AVI **PASS** except HEVC/MKV timestamp warning on FFmpeg 4.2.2 (see risks) |
| Video tools | Crop, trim, compress, GIF maker CONFIRMED | FFmpeg filters (`crop`, `-ss/-to`, CRF, `palettegen`) | Trim, CRF+scale compress (3.37 MB→0.34 MB), fps change, GIF **PASS** |
| Audio conversion | MP3/OGG/WAV and Audio Converter CONFIRMED | FFmpeg (lame, vorbis, opus, flac, aac, pcm) | MP3/WAV/FLAC/OGG/M4A/Opus **PASS** |
| Audio processing | MP3/WAV compressors CONFIRMED; API: trim, codec, bitrate, channels | FFmpeg (`loudnorm`, `-ac`, `-ar`, `-b:a`) | Loudness normalisation, mono downmix **PASS** |
| PDF manipulation | Merge, split, rotate, crop, organize, flatten, resize, unlock, protect, extract pages/images, page remover CONFIRMED | pypdf (structure ops), qpdf (repair/linearize/encrypt), pypdfium2 (render) | Merge/split/rotate/extract/AES-256 protect+unlock **PASS** |
| PDF compression | 4 levels + grayscale CONFIRMED | Ghostscript `-dPDFSETTINGS` (AGPL!) or qpdf + image recompression via pypdf/Pillow (permissive) | Not verified (Ghostscript/qpdf not installed) |
| PDF ↔ image | PDF→JPG, JPG→PDF, HEIC→PDF CONFIRMED | Pillow (images→PDF), pypdfium2 / Poppler `pdftoppm` (PDF→images) | Images→PDF **PASS**; PDF→image not verified |
| Document conversion | DOCX→PDF, PDF→Word, Document Converter CONFIRMED | LibreOffice headless (office formats), Pandoc (markup), pdf2docx (PDF→DOCX, AGPL via PyMuPDF — flag) | Not verified (LibreOffice not installed) |
| E-book | EPUB↔PDF, EPUB→MOBI, PDF→EPUB CONFIRMED | Calibre `ebook-convert` (GPLv3) | Not verified |
| Archive | RAR/ZIP/TAR/GZ/7Z claimed, password archives claimed | Python `zipfile`/`tarfile` (stdlib), libarchive (read many incl. RAR), 7-Zip CLI (7z create). **RAR creation is not possible with open source** (RAR compressor is proprietary) | ZIP→TAR.GZ, path-traversal and bomb detection **PASS** |
| OCR | Not observed in nav | Tesseract + OCRmyPDF | Not verified |
| Metadata | Strip metadata option CONFIRMED | Pillow/ExifTool (ExifTool: Perl Artistic/GPL), FFmpeg `-map_metadata -1` | EXIF strip **PASS** |
| HTML→PDF, website screenshot | API only CONFIRMED | Headless Chromium (Playwright) — security-heavy (SSRF); defer | — |
| Unit / time converters | CONFIRMED | Out of scope (not file conversion) | — |
| AI image tools | External sister site | Out of scope for Phase 1–3 | — |

## Category priority for OpenConvert (by user value × feasibility)

1. Image, audio, video, PDF-structure (engines verified, permissive or manageable licences).
2. Documents (LibreOffice), PDF compression (Ghostscript licence decision), e-books (Calibre).
3. Archives with strict extraction limits; OCR.
4. HTML→PDF / screenshots (only after SSRF hardening), AI tools (out of scope).
