# Engine Verification Results (spike)

`python spikes/engine_verification.py` was run on Windows-11-10.0.26300-SP0 with Python 3.12.1 (AMD64).
Every input is a synthetic file that the script generates itself. No third-party content is used.
Each output is checked independently: Pillow outputs are re-opened, FFmpeg outputs are fully decoded with their duration and streams checked, pypdf outputs have their pages, rotation and encryption checked, and archives have their members listed.

**Current result: 39 passed, 0 failed.** Raw data is in `results/engine-verification.json`.

| Engine | Operation | Result | In → Out bytes | Seconds | Detail |
|---|---|---|---|---|---|
| pillow | png->jpg | PASS | 9863 → 60629 | 0.02 | JPEG (1200, 800) RGB |
| pillow | png->webp | PASS | 9863 → 11300 | 0.453 | WEBP (1200, 800) RGBA |
| pillow | png->tiff | PASS | 9863 → 3840154 | 0.01 | TIFF (1200, 800) RGBA |
| pillow | png->bmp | PASS | 9863 → 2880054 | 0.016 | BMP (1200, 800) RGB |
| pillow | png->gif | PASS | 9863 → 185582 | 0.026 | GIF (1200, 800) P |
| pillow | png->ico | PASS | 9863 → 6668 | 0.046 | ICO (256, 171) RGBA |
| pillow | png->avif | PASS | 9863 → 9547 | 0.127 | AVIF (1200, 800) RGBA |
| pillow | jpeg quality 95/60/25 | PASS | 9863 → - | - | {95: 88321, 60: 40059, 25: 30588} |
| pillow | resize width=600 keep-aspect | PASS | 9863 → 11781 | 0.047 | (600, 400) |
| pillow | strip EXIF metadata | PASS | 64079 → 63910 | 0.011 | before=True after=False |
| pillow | decompression-bomb guard | PASS | 9863 → - | 0.001 | DecompressionBombError |
| ffmpeg | locate binary | PASS | - → - | - | ffmpeg version 7.1-essentials_build-www.gyan.dev Copyright (c) 2000-2024 the FFmpeg developers |
| ffmpeg | generate 720p30 6s test video | PASS | - → 3372210 | 1.292 | dur=6.0 [('Video', 'h264'), ('Audio', 'aac')] |
| ffmpeg | mp4->webm (vp9/opus) | PASS | 3372210 → 2652938 | 1.907 | dur=6.02 [('Video', 'vp9'), ('Audio', 'opus')] |
| ffmpeg | mp4->mkv (h265/aac) | PASS | 3372210 → 1183987 | 1.31 | dur=6.02 [('Video', 'hevc'), ('Audio', 'aac')] |
| ffmpeg | mp4->mov (stream copy) | PASS | 3372210 → 3372261 | 0.334 | dur=6.0 [('Video', 'h264'), ('Audio', 'aac')] |
| ffmpeg | mp4->avi (mpeg4/mp3) | PASS | 3372210 → 4486340 | 0.727 | dur=6.05 [('Video', 'mpeg4'), ('Audio', 'mp3')] |
| ffmpeg | compress crf28 + 480p | PASS | 3372210 → 338682 | 0.728 | dur=6.02 [('Video', 'h264'), ('Audio', 'aac')] size 3372210->338682 |
| ffmpeg | fps 30->15 | PASS | 3372210 → 1491504 | 0.956 | dur=6.13 [('Video', 'h264'), ('Audio', 'aac')] |
| ffmpeg | trim 1.0s..3.5s | PASS | 3372210 → 799440 | 1.031 | dur=2.5 [('Video', 'h264'), ('Audio', 'aac')] |
| ffmpeg | video->gif (palette) | PASS | 3372210 → 492502 | 1.033 | dur=6.0 [('Video', 'gif')] |
| ffmpeg | extract mp3 192k | PASS | 3372210 → 145875 | 0.256 | dur=6.05 [('Audio', 'mp3')] |
| ffmpeg | extract wav 44.1k stereo | PASS | 3372210 → 1061298 | 0.275 | dur=6.02 [('Audio', 'pcm_s16le')] |
| ffmpeg | extract flac | PASS | 3372210 → 346372 | 0.252 | dur=6.02 [('Audio', 'flac')] |
| ffmpeg | extract ogg vorbis | PASS | 3372210 → 18345 | 0.292 | dur=6.02 [('Audio', 'vorbis')] |
| ffmpeg | extract m4a aac 128k | PASS | 3372210 → 96877 | 0.355 | dur=6.02 [('Audio', 'aac')] |
| ffmpeg | extract opus mono 64k | PASS | 3372210 → 58948 | 0.374 | dur=6.02 [('Audio', 'opus')] |
| ffmpeg | loudnorm EBU R128 | PASS | 3372210 → 97299 | 0.432 | dur=6.05 [('Audio', 'mp3')] |
| ffmpeg | corrupted input rejected | PASS | 6144 → - | 0.062 | exit=3199971767 produced=False |
| pillow | images->pdf (3 pages) | PASS | 9863 → 106744 | 0.053 | pages=3 |
| pypdf | merge 3+3 pages | PASS | 106744 → 213085 | 0.028 | pages=6 |
| pypdf | split into single pages | PASS | 106744 → - | 0.04 | 3 files |
| pypdf | rotate page 2 by 90 | PASS | 106744 → 106803 | 0.018 | [0, 90, 0] |
| pypdf | extract pages 1,3 | PASS | 106744 → 71210 | 0.017 |  |
| pypdf | protect AES-256 + unlock w/ password | PASS | 106744 → 107841 | 0.049 | encrypted=True decrypt=True |
| stdlib | zip->tar.gz | PASS | 11380 → 11367 | 0.008 | ['data/numbers.csv', 'docs/readme.txt'] |
| stdlib | detect zip path traversal | PASS | 220 → - | 0.004 | rejected=['../../escape.txt'] |
| stdlib | detect high-ratio archive (bomb) | PASS | 48720 → - | 0.36 | declared=50000000 ratio=1029x (policy limit 100x) |
| stdlib | magic-byte sniff beats extension | PASS | 9863 → - | 0.01 | {"gradient.png": "png", "three_pages.pdf": "pdf", "sample.zip": "zip", "source.mp4": "isobmff(mp4/mov/m4a/avif |

## History

- **2026-11-24 (Phase 1):** 38 passed, 1 failed. FFmpeg 4.2.2 (bundled with imageio-ffmpeg 0.5.1) wrote HEVC/MKV output that, when decoded, reported `non monotonically increasing dts` (KI-001).
- **2026-11-25 (M1):** the same matrix was re-run with FFmpeg 7.1 (imageio-ffmpeg 0.6.0) and passes 39/39. **KI-001 is resolved** by ADR-007 (minimum FFmpeg 6). The core now refuses FFmpeg older than 6.0 (`openconvert engines` shows the reason).

## Not covered (engines not available on this host)

LibreOffice, Ghostscript, qpdf, PDFium rendering, libvips, ImageMagick, libheif, LibRaw, 7-Zip/libarchive, Calibre and Tesseract. They are planned for the M3 Docker matrix.
