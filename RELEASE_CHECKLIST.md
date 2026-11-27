# Release checklist: OpenConvert 0.1.0

Tick an item only when its evidence exists, and link the evidence. State as of the M5 report (2026-11-26): `[x]` = done with evidence, `[ ]` = open. ⚖ = needs legal review. **F** = founder decision.

## A. Founder and legal gates (blocking)
- [ ] **F ⚖** Codec and patent policy for shipped binaries (ADR-010): desktop FFmpeg (H.264, HEVC, AAC encoders) and the Docker image.
- [ ] **F ⚖** FFmpeg Corresponding Source plan for the desktop installer: host gyan.dev sources, build our own FFmpeg, or don't bundle it (LICENSING-REVIEW L-01).
- [ ] **F ⚖** Source availability for the GPL/AGPL packages in the Docker image, if the image is published (L-03).
- [ ] **F ⚖** Confirm the AGPL/GPL combination view and the hosted-mode source link (L-04).
- [ ] **F** Trademark and domain check for "OpenConvert" (L-13).
- [ ] **F** Whether any official image includes non-free `7zip-rar` for RAR support (L-10).
- [ ] **F** Code-signing certificate for the Windows installer (KI-013).
- [ ] **F** Contact address for `SOURCE-OFFER.txt` and `SECURITY.md`.
- [ ] **F** Approval to push the repository and publish binaries.

## B. Engineering (blocking)
- [x] Navigation-lock bypass fixed in source (M5-SEC-01, commit `07847eb`, Rust unit tests).
- [x] Rebuilt the installer with the M5-SEC-01 fix (`0c555869…`). Re-ran install, check ×2, a manual window check and uninstall: all PASS (`docs/release/evidence/retest-fixed-installer-results.md`). The firewall test was not repeated.
- [ ] Add the 5 missing crate licence texts (L-05), regenerate the inventory, rebuild.
- [ ] Push to a private remote first and get **every CI job green**. CI has never run.
- [ ] Investigate M5-DESK-01: processes lingered for more than 15 s after close in 1 of 6 check runs.
- [ ] Decide on and document uninstall data removal (M5-SEC-03): an "also delete my data" option in the uninstaller, or clear documentation (documentation done).
- [ ] Finalise `SOURCE-OFFER.txt` (remove DRAFT, real URL).
- [ ] Tag `v0.1.0`, produce the source archive (`docs/release/SOURCE-DISTRIBUTION.md`).
- [ ] Final `SHA256SUMS.txt` for the installer, the source archive and the FFmpeg source, published with the release.

## C. Verification already done (M5 evidence)
- [x] Host suite: lint clean; pytest with skip reasons recorded (M5 report §3).
- [x] Container suite on a freshly built image: 233 passed, 22 skipped (reasons recorded).
- [x] PostgreSQL tests against a throwaway PostgreSQL 17.2: 6/6.
- [x] RAR with real libarchive fixtures in a RAR-capable evaluation image: 26/26, as root and as the `oc` user.
- [x] Web: type-check and build, Vitest 14/14, Playwright 12/12.
- [x] Normal Windows install through Explorer: install, check, uninstall and reinstall (`docs/release/evidence/`). Includes the failed first run.
- [x] Offline run with outbound firewall rules for both executables. The rules were removed afterwards and their removal verified.
- [x] Real UI flow on the installed app: native file dialog, PNG→WebP, download to Downloads.
- [x] Licence inventory generated from the real builds; notices and licence files shipped in the installer.
- [x] CI workflow linted (actionlint 1.7.4).

## D. Release-day steps (after A and B)
- [ ] Bump the version where needed; move CHANGELOG "Unreleased" to `0.1.0 – <date>`.
- [ ] Build from a clean checkout of the tag. Compare the SHA-256 with the CI artifact.
- [ ] Sign the installer, then record the checksum of the signed file.
- [ ] Publish the source, binaries, checksums, notices and SOURCE-OFFER together.
- [ ] Update `SECURITY.md` "Supported versions".
