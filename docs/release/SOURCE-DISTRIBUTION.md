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

## 2. FFmpeg bundled in the desktop installer (GPL-3.0-or-later) ⚖
The desktop app ships `sidecar/_internal/engines/ffmpeg-*.exe`. It comes from the imageio-ffmpeg 0.6.0 wheel, which contains the gyan.dev "essentials" 7.1 build. Its configuration is in `licenses/ffmpeg/BUILD-CONFIGURATION.txt`.
1. Obtain the complete Corresponding Source for **that exact binary**: the FFmpeg 7.1 source, plus the source of every statically linked library at the versions used, plus the build scripts. gyan.dev publishes build information, but whether it is complete must be checked.
2. Alternatively (recommended for control), build FFmpeg ourselves with a documented script and a chosen configuration. Ship that binary instead and publish the script with the source. This would also let us drop codecs with patent concerns (ADR-010) and network libraries the app does not need.
3. Host the source archive with the binaries, for as long as the binaries are offered and for at least 3 years. Then finalise `SOURCE-OFFER.txt`: real URL, contact address, and remove "DRAFT".

## 3. Docker image (if published to a registry) ⚖
The image contains Debian 13 packages, several of them GPL/AGPL (FFmpeg, Ghostscript, Calibre and others).
1. Record the exact package versions: `docs/release/inventory/docker-debian-packages.tsv`, regenerated for the published image.
2. Make their source available, for example a mirror of the matching Debian source packages (`apt-get source`, or snapshot.debian.org for those versions), or a written offer.
3. Publish the image digest and tag next to the source location.

## 4. Third-party licence texts
- Desktop: `python infrastructure/licenses/collect_desktop.py` (run by `apps/desktop/build.py`) collects them into the installer under `licenses\`. First add the 5 missing crate licence texts (LICENSING-REVIEW L-05).
- Docker: Debian copyright files are in the image (`/usr/share/doc/*/copyright`).

## 5. Verification before publishing
- [ ] The source archive builds the same installer (`python apps/desktop/build.py all` from a clean checkout of the tag).
- [ ] `SHA256SUMS.txt` covers the installer, the source archive and the FFmpeg source.
- [ ] `SOURCE-OFFER.txt` no longer says DRAFT and has a working contact address.
