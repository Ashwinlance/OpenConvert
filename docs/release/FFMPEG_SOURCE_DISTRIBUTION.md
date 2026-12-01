# FFmpeg source distribution (GPL Corresponding Source)

**Status (2026-11-30):**
- **Engineering: RESOLVED.** The desktop app now bundles an FFmpeg binary built by OpenConvert from pinned, verified upstream sources. Its complete Corresponding Source archive exists, and it reproduces the binary byte for byte.
- **Distribution: BLOCKED.** The archive is not hosted anywhere yet. The download location and contact in `SOURCE-OFFER.txt` are placeholders, and ⚖ counsel should confirm the points in section 6. This document does **not** claim legal compliance.

## 1. Previous binary: why its source requirement could not be met
| Item | Finding |
|---|---|
| Binary | `ffmpeg-win-x86_64-v7.1.exe` from the imageio-ffmpeg 0.6.0 wheel. SHA-256 `2ce797a0f88d7f067180338fb227f7b1928ea727bd9a4d7a1d022f7c52af71a3`, 87,638,016 bytes |
| Provenance | **Byte-identical** to `bin/ffmpeg.exe` in gyan.dev's official `ffmpeg-7.1-essentials_build.7z`. Downloaded from the GitHub mirror `GyanD/codexffmpeg`, release 7.1 (2024-09-30); archive SHA-256 `4d903da24c1c07ee72e08a38689327ab0593da9d8802beae2fc50868c0c04cfe` |
| Licence | GPL-3.0 (`--enable-gpl --enable-version3`), built with MSYS2 GCC 14.2.0 |
| Source published by the builder | Only a link to the FFmpeg commit (`b08d7969c5`). gyan.dev's builds page offers "source code @ github" links to FFmpeg commits, nothing more |
| Static libraries | About 35 external libraries: x264, x265, libaom, libvpx, libwebp, libass, freetype, harfbuzz, fribidi, GnuTLS, libssh, SRT, ZMQ, AviSynth+, SDL2, libopenmpt and others. The package README gives versions only as git-describe strings (e.g. `aom v3.10.0-110-g3817481261`). It omits zlib, bzip2, lzma, GnuTLS, GMP, libxml2, iconv, fontconfig and OpenJPEG, and gives no build scripts or patches (media-autobuild_suite) |
| Conclusion | **Exact source correspondence cannot be established** from public material. The binary was therefore **replaced**, not documented as compliant |

## 2. Replacement: OpenConvert's reproducible build
Build recipe: `infrastructure/ffmpeg/` (see its README).

| Item | Value |
|---|---|
| Binary | `ffmpeg.exe`, version `7.1.5-openconvert`, 45,994,496 bytes |
| **SHA-256** | **`51184335c6987c899a4b69491d9d01a90d13358e00e18cb916ffbfcc16f03ab2`** (recorded in `infrastructure/ffmpeg/ffmpeg.exe.sha256`) |
| Licence | GPL-2.0-or-later (`--enable-gpl`; x264 and x265 are GPL-2.0-or-later; nothing requires v3) |
| Sources | 12 upstream archives, **unmodified, no patches**: FFmpeg 7.1.5, x264 `b35605a`, x265 4.1, libvpx 1.15.2, libaom 3.15.3, LAME 3.100, Opus 1.5.2, libogg 1.3.6, libvorbis 1.3.7, zlib 1.3.2, bzip2 1.0.8, xz 5.8.4 |
| Source authenticity | OpenPGP signatures verified for FFmpeg, aom, zlib, bzip2 and xz. SHA256SUMS published by Xiph for Opus, Ogg and Vorbis. Cross-checked against a second official source for x265 (VideoLAN = Bitbucket), x264 (archive = git commit tree), libvpx (archive = git tag tree) and LAME (widely published hash). Details are in `sources.lock.json` |
| Toolchain | Debian 13 (base image pinned by digest), packages from snapshot.debian.org `20261126T000000Z`: MinGW-w64 GCC 14.2.0 (posix threads), binutils 2.44, mingw-w64 12.0.0, NASM 2.16.03, CMake 3.31.6. Exact package list in `BUILDINFO.txt` |
| Configuration | `--enable-gpl --disable-autodetect --disable-network --enable-w32threads` + the 11 external libraries; ffplay and ffprobe not built. Full line in `BUILDINFO.txt` |
| Runtime dependencies | Windows system DLLs only: kernel32, msvcrt, user32, gdi32, ole32, oleaut32, shell32, shlwapi, bcrypt, avicap32 |
| Functional parity | The engine offers the same 6 operations, 5 video codecs and 6 audio codecs as with the previous binary. Final host test suite with this binary: 247 passed, 0 failed, 22 skipped (heavy engines not installed, PostgreSQL, symlink privilege); the 21 FFmpeg engine tests pass; the installed RC converts with it |

## 3. Corresponding Source archive
| Item | Value |
|---|---|
| File | `openconvert-ffmpeg-7.1.5-win64-source.tar` (created by `infrastructure/ffmpeg/make_source_bundle.py`; local copy in `dist/source/`, not in git) |
| Size / members | 41,052,160 bytes, 51 files |
| **SHA-256** | **`9e9ac5849ed191a85d43d78095ac5f1e4c02efbb228a3fc712c0159332bf51bc`** (final; deterministic: two separate generations gave the same hash; its `.sha256` file verifies with `sha256sum -c`). Earlier generations `b9b30b96…` and `30265b74…` differed only in `build/README.md` and `build/make_source_bundle.py` |
| Contents | `README.txt` (binary ↔ source relationship, rebuild steps, expected hash); `BUILDINFO.txt`; `sources/` (12 archives + 5 signatures); `build/` (Dockerfile, build.sh, CMake toolchain file, pe_normalize.py, lock file, fetch and bundling scripts, apt relay, README); `licenses/` (texts of all 12 components + MinGW-w64/GCC runtime copyright files) |
| Self-check | The script re-reads the archive. It verifies all 17 upstream files against `sources.lock.json` and confirms the build files, BUILDINFO and licences are present |

## 4. Reproducibility report
| Build | Conditions | `ffmpeg.exe` SHA-256 |
|---|---|---|
| 1 | Toolchain layer from cache, all libraries and FFmpeg compiled | `c521ab2d…` before normalisation → **`51184335…`** after |
| 2 | **`--no-cache`**: complete rebuild including the toolchain install | `d5a12a46…` before → **`51184335…`** after |
| 3 | With `pe_normalize.py` built into the build | **`51184335…`** |
| 4 | **From the source archive alone** (`b9b30b96…`), `--no-cache`, following its README | **`51184335…`** |
| 5 | **From the final source archive** (`9e9ac584…`), `--no-cache`, following its README | **`51184335…`** |

Builds 1 and 2 differed in exactly **4 bytes**: the PE header `TimeDateStamp`, which `strip` sets to the build time, and the PE `CheckSum` that depends on it. `pe_normalize.py` sets the timestamp to 0 and recomputes the checksum. The recomputed checksum matches Windows' own `MapFileAndCheckSumW` (`0x02be9bfe`). No code or data bytes differ. BUILDINFO and licence outputs were identical.

### 4.1 Rebuild from the archive
Both archive rebuilds (builds 4 and 5) were done in an empty folder holding only the extracted archive, with `docker build --no-cache` exactly as its README says. That includes the toolchain installation from the pinned Debian snapshot. Both produced the shipped binary byte for byte. The archive therefore contains everything needed: sources, scripts and pinned environment. Evidence: `docs/release/evidence/closure/ffmpeg-reproducibility-normalisation.txt`.

## 5. How users get the source (proposed, founder to approve)
1. Publish the archive and its `.sha256` **next to the installer** for every release that bundles this binary, for as long as the installer is offered. GPLv2 §3(a): source accompanying the binary.
2. Keep the written offer in `SOURCE-OFFER.txt` for at least three years. GPLv2 §3(b).
3. Retrieval and installation guide for recipients:
   ```text
   1. Download openconvert-ffmpeg-7.1.5-win64-source.tar and .sha256 from the release page.
   2. Verify:  sha256sum -c openconvert-ffmpeg-7.1.5-win64-source.tar.sha256
              (PowerShell: Get-FileHash <file> -Algorithm SHA256)
   3. tar -xf openconvert-ffmpeg-7.1.5-win64-source.tar ; cd openconvert-ffmpeg-7.1.5-win64-source
   4. Read README.txt, then:
      docker build --build-context sources=sources -f build/Dockerfile --output type=local,dest=out build
   5. Compare out/ffmpeg.exe with the installed one (sidecar\_internal\engines\ffmpeg.exe):
      both must have SHA-256 51184335c6987c899a4b69491d9d01a90d13358e00e18cb916ffbfcc16f03ab2
   ```
4. CI (`ffmpeg-win64` job) rebuilds on every push, fails if the hash differs from `ffmpeg.exe.sha256`, and attaches the archive as an artifact.

## 6. Matters for qualified legal review ⚖
1. Does hosting the archive next to the installer (and on request for 3 years) satisfy GPLv2 §3 for this distribution model (GitHub release pages, possibly mirrors)?
2. The statically linked **MinGW-w64 CRT/winpthreads and GCC runtime (libgcc, libstdc++)** are not in the archive as source. Their licence texts are included, and their Debian source packages (exact versions in BUILDINFO) are on snapshot.debian.org. Is the GPLv2 "major components of the operating system / compiler" exception enough, or should these sources be added? Adding them would mean the `mingw-w64` and `gcc-mingw-w64` Debian source packages, about 100 MB more.
3. Is GPL-2.0-or-later for the binary combined with the AGPL-3.0-or-later application (separate processes) acceptable as documented in `LICENSING-REVIEW.md`?
4. Codec patents are a separate question: `CODEC_PATENT_REVIEW.md`.

## 7. Docker image
The self-hosted image keeps Debian's FFmpeg 7.1.5 package (GPL-2.0-or-later). Its source is Debian's source package for the exact version (`apt-get source ffmpeg`, snapshot.debian.org). Publishing the image still needs the source-availability arrangement in `SOURCE-DISTRIBUTION.md` §3. That remains open.
