# Source distribution: how to prepare it for a release

Nothing here has been done yet. Nothing has been published. Complete these steps before any binary is distributed. Get the founder's approval and, where marked ⚖, legal review first (see `LICENSING-REVIEW.md`).

## 1. OpenConvert itself (AGPL-3.0-or-later)
1. Tag the exact commit the binaries were built from: `git tag -a v0.1.0 <commit>`.
2. Produce the source archive from the tag. It includes the build scripts and the lock files:
   ```powershell
   git archive --format=tar.gz --prefix=openconvert-0.1.0/ -o dist/openconvert-0.1.0-src.tar.gz v0.1.0
   ```
3. Publish it next to the binaries, with its SHA-256 in `SHA256SUMS.txt`.
4. Web/hosted mode: add a visible "Source code" link to the UI that points to the exact running version (AGPL §13). This is not implemented yet.

## 2. FFmpeg bundled in the desktop installer (GPL-2.0-or-later)
**Prepared (M5 closure).** The installer bundles OpenConvert's own reproducible FFmpeg build. Its Corresponding Source archive is made by
`python infrastructure/ffmpeg/make_source_bundle.py` and verified, and it rebuilds the shipped binary byte for byte. The full process, hashes and
retrieval guide are in `FFMPEG_SOURCE_DISTRIBUTION.md`. Still to do:
1. Host `openconvert-ffmpeg-<version>-win64-source.tar` and its `.sha256` next to the installer, for as long as the installer is offered.
2. Finalise `SOURCE-OFFER.txt`: real URL and contact, remove "DRAFT". Keep the written offer for at least 3 years.
3. ⚖ Counsel to answer `FFMPEG_SOURCE_DISTRIBUTION.md` §6.

## 3. Docker image (if published to a registry) ⚖
The image contains Debian 13 packages, several of them GPL/AGPL (FFmpeg, Ghostscript, Calibre and others).
1. Record the exact package versions: `docs/release/inventory/docker-debian-packages.tsv`, regenerated for the published image.
2. Make their source available, for example a mirror of the matching Debian source packages (`apt-get source`, or snapshot.debian.org for those versions), or a written offer.
3. Publish the image digest and tag next to the source location.

## 4. Third-party licence texts
- Desktop: `python infrastructure/licenses/collect_desktop.py` (run by `apps/desktop/build.py`) collects them into the installer under `licenses\`. Every component has its licence text (0 need review); texts missing from published crates are supplied with provenance (`RUST_DEPENDENCY_LICENCES.md`).
- Docker: Debian copyright files are in the image (`/usr/share/doc/*/copyright`).

## 5. Verification before publishing
- [ ] The source archive builds the same installer (`python apps/desktop/build.py all` from a clean checkout of the tag).
- [ ] `SHA256SUMS.txt` covers the installer, the OpenConvert source archive and the FFmpeg Corresponding Source archive.
- [ ] `SOURCE-OFFER.txt` no longer says DRAFT and has a working contact address.
