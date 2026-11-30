# FFmpeg for the OpenConvert desktop app: reproducible source build

The Windows desktop app bundles an FFmpeg binary built **here, from pinned upstream sources**, so
that OpenConvert can publish the complete Corresponding Source of the exact binary it distributes
(GPL-2.0-or-later). Background and status: `docs/release/FFMPEG_SOURCE_DISTRIBUTION.md`.

## What is built
FFmpeg 7.1.5 with exactly the external libraries OpenConvert's FFmpeg engine uses:

| Purpose in OpenConvert | Library | Version | Licence |
|---|---|---|---|
| H.264 encoding | x264 | stable `b35605a` (2025-06-08) | GPL-2.0-or-later |
| H.265/HEVC encoding | x265 | 4.1 | GPL-2.0-or-later |
| VP9 encoding | libvpx | 1.15.2 | BSD-3-Clause + patent grant |
| AV1 encoding and decoding | libaom | 3.15.3 | BSD-2-Clause + AOM patent licence |
| MP3 encoding | LAME | 3.100 | LGPL-2.0-or-later |
| Opus encoding | libopus | 1.5.2 | BSD-3-Clause |
| Vorbis encoding | libvorbis + libogg | 1.3.7 / 1.3.6 | BSD-3-Clause |
| Compressed data inside some formats | zlib, bzip2, liblzma | 1.3.2 / 1.0.8 / 5.8.4 | Zlib / bzip2 / 0BSD |

All of FFmpeg's own decoders, demuxers, muxers and filters are kept (default configuration), so
inputs are handled as before. Removed compared with the previously bundled third-party build:
- every network protocol (`--disable-network`);
- hardware encoders;
- external libraries the app never calls (subtitles rendering, AviSynth, SDL, GnuTLS, libssh, SRT, ZMQ, …).

The OpenConvert engine offers the same codecs with both builds (verified, see the M5 closure report).

## Build
```powershell
python infrastructure/ffmpeg/fetch_sources.py --dest build/ffmpeg-sources      # download + verify SHA-256
docker build --build-context sources=build/ffmpeg-sources -f infrastructure/ffmpeg/Dockerfile `
    --output type=local,dest=build/ffmpeg-win64 infrastructure/ffmpeg
python infrastructure/ffmpeg/make_source_bundle.py --sources build/ffmpeg-sources `
    --build build/ffmpeg-win64 --out dist/source                                # Corresponding Source archive
```
Output: `build/ffmpeg-win64/ffmpeg.exe`, `BUILDINFO.txt` (configure line, toolchain package
versions, SHA-256), `licenses/` and `SHA256SUMS`. `apps/desktop/build.py` bundles this binary and
refuses to continue if its SHA-256 differs from `BUILDINFO.txt`.

**Deep checkouts on Windows:** some file names exceed Windows' 260-character path limit under a deep folder. In that case, use short folders, e.g. `--dest %TEMP%\ocff\src` and `dest=%TEMP%\ocff\out`, and set `OC_FFMPEG_DIR=%TEMP%\ocff\out` for `apps/desktop/build.py`. This is the same reason the desktop build works in `%TEMP%\ocd`.

**If containers cannot reach the Debian archive** (some institutional networks block it): run
`python infrastructure/ffmpeg/apt_https_relay.py` and add
`--build-arg APT_PROXY=http://host.docker.internal:3142` to the `docker build` command. apt still
verifies every signature and hash, so the relay cannot change what gets installed.

## Reproducibility
- The base image is pinned by digest, the toolchain by a Debian snapshot date, and the sources by SHA-256.
- Build paths are mapped out of the binary (`-ffile-prefix-map`).
- The PE header timestamp is zeroed and its checksum recomputed (`pe_normalize.py`).

Independent builds from scratch produce byte-identical `ffmpeg.exe` files. Results are in the M5 closure report.

## Changing versions
1. Edit `sources.lock.json` (URL, SHA-256 and verification note) and the matching file names in `build.sh`.
2. Re-run the build twice, from scratch, and compare the hashes.
3. Run the FFmpeg engine tests with `OPENCONVERT_FFMPEG=build/ffmpeg-win64/ffmpeg.exe`.
4. Regenerate the source archive.
