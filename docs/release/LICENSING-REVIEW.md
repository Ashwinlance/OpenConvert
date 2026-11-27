# Licensing and distribution review: OpenConvert 0.1.0

**Status:** engineering audit, 2026-11-26. **This is not legal advice and makes no claim of compliance.**
It records which components each distributable contains, what their licences say they require, and
which questions need a qualified lawyer (marked ⚖). Adding notice files to the installer does **not**
by itself make a distribution compliant.

Sources of truth (generated from the real builds, not hand-written):
- Desktop: `docs/release/inventory/desktop-components.{md,json}`, 274 components, produced by
  `infrastructure/licenses/collect_desktop.py` from the PyInstaller analysis, `cargo metadata`
  (x86_64-pc-windows-msvc), the npm production tree and the FFmpeg build configuration.
- Docker image: `docs/release/inventory/docker-debian-packages.tsv` (643 packages),
  `docker-python-packages.tsv` (23), `docker-ffmpeg-buildconf.txt`.

## 1. What is distributed, per channel

| Channel | Distributes binaries? | Contains copyleft binaries |
|---|---|---|
| Source repository | No (source only, plus BSD-2 test fixtures from libarchive) | No |
| Windows installer `OpenConvert_0.1.0_x64-setup.exe` | **Yes** | FFmpeg (GPL-3.0-or-later), PyInstaller bootloader (GPL-2.0+ with exception), MPL-2.0 crates |
| Docker image `openconvert:<tag>` (if published to a registry) | **Yes** | FFmpeg (GPL-2.0+), Ghostscript (AGPL-3.0), Calibre (GPL-3.0), LibreOffice (MPL-2.0), many Debian GPL/LGPL packages |
| Web/hosted mode | Network use of AGPL OpenConvert and AGPL Ghostscript | AGPL §13 applies to OpenConvert itself |

## 2. Findings

| # | Finding | Evidence | Status |
|---|---|---|---|
| L-01 | **FFmpeg in the desktop app is GPL-3.0-or-later** (gyan.dev "essentials" 7.1, `--enable-gpl --enable-version3`, statically links x264, x265, libaom, dav1d, SVT-AV1, libvpx, LAME, Opus, Vorbis, GnuTLS, libssh, SRT, ZMQ and others). Distributing it obliges us to offer the **Corresponding Source** for that exact binary, including every statically linked library and the build scripts. | `licenses/ffmpeg/BUILD-CONFIGURATION.txt` in the install folder | ⚖ **Open.** `SOURCE-OFFER.txt` is a draft; no source archive is hosted. We did not build this binary, so we do not yet hold its exact Corresponding Source. Options for the founder and counsel: (a) host gyan.dev's published sources and build scripts for that version, after confirming they are complete; (b) build FFmpeg ourselves from source with a reduced, LGPL-only or GPL configuration and publish the scripts; (c) not bundle FFmpeg. |
| L-02 | **Codec patents** (H.264, HEVC, AAC, possibly others) for the encoders in both FFmpeg builds. Copyright licences do not cover patents. | ADR-010 | ⚖ **Open.** It depends on jurisdiction and distribution model. A founder and counsel decision is needed before any binary is published. Option: a reduced-codec build. |
| L-03 | **Docker FFmpeg is GPL-2.0-or-later** (Debian 7.1.5, `--enable-gpl`, x264, x265). Ghostscript **AGPL-3.0** and Calibre **GPL-3.0** are also in the image. | `docker-ffmpeg-buildconf.txt`, `docker-debian-packages.tsv` | ⚖ Publishing the image redistributes them. The source must be available: Debian source packages for the exact versions (snapshot.debian.org), or a written offer. Not yet arranged. |
| L-04 | **OpenConvert is AGPL-3.0-or-later** (founder-approved). Combining with GPL-3.0 FFmpeg (separate process, invoked by argv) and AGPL Ghostscript (separate process) is believed compatible. Whether separate-process use is "aggregation" is a legal question. | ADR-006, `LICENSE` | ⚖ Confirm with counsel. AGPL §13: the hosted mode must offer its source to network users. The UI has no "Source" link yet. |
| L-05 | **5 Rust crates ship no licence file** in their crate package: alloc-stdlib 0.3.0 (BSD-3-Clause), selectors 0.38.0 (MPL-2.0), webview2-com, webview2-com-macros, webview2-com-sys (MIT). BSD-3 and MIT require the licence text to accompany binaries. | inventory "review needed: 5" | **Open, engineering.** Add the upstream licence texts to `infrastructure/licenses/texts/` and rebuild. |
| L-06 | **MPL-2.0** crates (cssparser, cssparser-macros, dtoa-short, option-ext, selectors) are unmodified. MPL requires telling recipients where to get their source. | THIRD_PARTY_NOTICES | Noted in the notices (crates.io, exact versions). ⚖ Confirm this is sufficient. |
| L-07 | **PyInstaller bootloader**: GPL-2.0-or-later with the Bootloader exception, which permits distribution with non-GPL programs. | inventory | Believed fine. No action other than shipping the notice, which is done. |
| L-08 | **Inter font** (OFL-1.1) is bundled in the UI. | inventory | Permitted. The OFL text is shipped. |
| L-09 | **NSIS** installer stub (zlib/libpng-style and others) and the nsis_tauri_utils plugin (MIT/Apache-2.0). | `licenses/nsis/NSIS-COPYING.txt` | Text shipped. NSIS COPYING was taken from NSIS 3.08 upstream. Verify it matches the stub Tauri downloaded. |
| L-10 | **RAR**: Debian's DFSG `7zip` has no RAR codecs. RAR extraction is therefore *not offered* in the default image or on a PC with such a 7-Zip. Enabling it needs non-free `7zip-rar` (Debian) or upstream 7-Zip, under the **unRAR licence restriction**: no use to recreate RAR compression. | `tests/engines/test_rar_archives.py`, ADR notes | ⚖ Founder decision: whether any official image may include `7zip-rar`. That would make the image contain non-free software. Currently it does not. |
| L-11 | **Test fixtures** `tests/fixtures/rar/*.rar` come from libarchive v3.7.7 (BSD-2-Clause). | `COPYING.libarchive`, `PROVENANCE.md` with SHA-256 values | Source repository only. Licence text is kept beside them. |
| L-12 | **Microsoft WebView2 Runtime** is not bundled. It is a system component. | `tauri.conf.json` | No redistribution. |
| L-13 | **Trademark "OpenConvert"** has not been checked. A similarly named product may exist. | PROJECT_STATUS | ⚖ Founder action before public release. |
| L-14 | The **Docker image's Python packages** (23) carry their licences in `*.dist-info`. The image's Debian packages carry them in `/usr/share/doc/*/copyright`. | inventory | Present in the image. A top-level notice in the image pointing to them is not yet added. |

## 3. Source-distribution obligations (summary, not legal advice)

| Component | Obligation as stated by its licence | Current state |
|---|---|---|
| OpenConvert (AGPL-3.0+) | Source for every binary, and for network users of a modified hosted version | Repository not public; no tag |
| FFmpeg, desktop (GPL-3.0+) | Corresponding Source, or a written offer valid for 3 years | Draft `SOURCE-OFFER.txt` only |
| FFmpeg, Ghostscript, Calibre and other GPL/LGPL Debian packages in the image | Corresponding Source | Not arranged |
| MPL-2.0 crates | Inform recipients where the source is | Notice says crates.io, at the inventory versions |

How to prepare the source distribution is in `docs/release/SOURCE-DISTRIBUTION.md`.
