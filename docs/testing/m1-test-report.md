# M1 Test Report (core foundation)

**Date:** 2026-11-25 · **Host:** Windows 11 (10.0.26300), Python 3.12.1, Pillow 13.0.0, pypdf 5.1.0, cryptography 44.0.0, FFmpeg 7.1 (gyan.dev essentials build, through imageio-ffmpeg 0.6.0).

## Result

```
python -m pytest -q --cov=openconvert
161 passed, 0 skipped
TOTAL coverage 92 %  (target ≥ 85 %)
```

Wall time is about 72 s. FFmpeg tests generate their own clips with `lavfi`.

| Suite | Tests | What it proves |
|---|---|---|
| `tests/unit/test_core_units.py` | 61 | Magic-byte detection for 20 signatures, including a disguised PNG and an HLS playlist that is rejected before reaching FFmpeg. Filename sanitising, option validation and injection rejection, registry matching and error codes, page parsing, state machine, password masking, FFmpeg argv hardening (protocol whitelist, metadata drop, codec/container rules). Also an AST scan that fails the build if any `shell=` other than `False` or any `os.system`/`os.popen` appears in the product. |
| `tests/unit/test_ops_inprocess.py` | 12 | Worker-side modules called in-process (for coverage), plus the CLI. |
| `tests/engines/test_image_pdf_archive.py` | 26 | Real Pillow, pypdf and archive conversions, each verified: PNG to 8 raster formats, resize, compress, EXIF strip and orientation, animated GIF to animated WebP, images to PDF, merge/split/rotate/extract/remove, protect/unlock with wrong-password handling, ZIP↔TAR.GZ, TAR→ZIP, safe extraction, packing files with duplicate names, concurrent batches. |
| `tests/engines/test_media.py` | 21 | Real FFmpeg 7.1: MP4 to WebM (VP9), MKV (HEVC), MOV, AVI and MP4 (downscaled, fps change); audio extraction to 7 formats; audio options with loudness normalisation; exact trim; compression; GIF; missing audio track explained; silent video; corrupt input; **real, monotonic progress from `-progress`**; codec/container mismatch rejected. |
| `tests/security/test_security.py` | 41 | Hostile **upload names** (shell metacharacters, traversal, NUL, newline, Windows device names) used for both converted output and archive members, zip slip, absolute paths and drive letters, symlinks in tar and zip, an 80 MiB zip bomb at about 1000×, member-count limit, size enforced while streaming for gzip, unknown content, disguised files, hostile filenames, input-size limit, pixel bomb, corrupt image, option injection, cancellation, scratch cleanup. Sandbox: timeout kill, **grandchild process killed** (Job Object), **memory limit enforced (256 MB cap against a 1.5 GB allocation)**, cancellation, shell strings refused, environment variables not leaked, worker never imports planted modules from its working directory. |

## Defects found and fixed during M1

| # | Defect | Fix |
|---|---|---|
| 1 | The privacy check treated TIFF's structural tags as EXIF, so every TIFF failed verification | Verification now looks for personal tags only (Make, Model, GPS, DateTime, Artist, …) |
| 2 | `options.validate` filled a `None` default before checking `required`, so required options were never enforced | Check `required` first |
| 3 | ZIP members written through `ZipFile.open(ZipInfo, "w")` were STORED, not deflated | Set `compress_type` explicitly |
| 4 | The archive ratio limit would reject small, very compressible files such as logs or CSV | Ratio limit applies only once the expanded size is over 64 MiB |
| 5 | Unexpected internal exceptions could abort a whole batch | The runner catches them, marks that one job `FAILED`, and the rest continue |
| 6 | Windows device names (`CON`, `NUL`, `COM1`…) passed through as output names | `safe_stem` appends `_` to reserved names |
| 7 | The first hostile-filename test wrote outside its temp folder and skipped `|` names on Windows | Rewritten to feed untrusted names as upload metadata (`display_names`), so the real threat is tested on every OS with no skips |
| — | Three test bugs: a GIF fixture whose frames Pillow merged, a wrong object in an assertion, Windows path escaping | Fixed in the tests |

## Not covered by M1 (honest gaps)

- CI on Linux and macOS: the workflow is written but **has not run**, because the repository has not been pushed.
- POSIX sandbox (`setrlimit`, `killpg`): the code exists, but it has only run on Windows.
- Persistent queue and server: these are M2.
- Engines that are not installed on this host (LibreOffice, Ghostscript and others): these are M3.
