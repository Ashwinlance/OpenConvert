# Release checklist: OpenConvert 0.1.0

Tick an item only when its evidence exists, and link the evidence. The state is as of the M5 final closure (2026-12-01): `[x]` = done with evidence, `[ ]` = open. ⚖ = needs legal or professional review. **F** = founder decision. Details are in `docs/release/M5-FINAL-CLOSURE-REPORT.md`.

## A. Founder, legal and professional gates (blocking)
- [ ] **F ⚖** Codec patent policy for shipped binaries: options A/B/C and questions for IP counsel (`CODEC_PATENT_REVIEW.md`).
- [ ] **F ⚖** Confirm the FFmpeg source-distribution approach (`FFMPEG_SOURCE_DISTRIBUTION.md` §6). Also decide whether the statically linked MinGW/GCC runtime sources must be added.
- [ ] **F ⚖** Source availability for the GPL/AGPL packages in the Docker image, if the image is published (L-03).
- [ ] **F ⚖** Confirm the AGPL/GPL combination view and the hosted-mode source link (L-04).
- [ ] **F ⚖** Trademark clearance by a professional. Preliminary search found several same-field projects named OpenConvert (`TRADEMARK_REVIEW.md`).
- [ ] **F** Whether any official image includes non-free `7zip-rar` (L-10).
- [ ] **F** Code signing: unsigned with checksums (provisional), SignPath after the first release, Certum OSS, OV certificate, or Artifact Signing if eligible (`CODE_SIGNING_POLICY.md`).
- [ ] **F** Create the project contact addresses and replace the placeholders (`CONTACT_AND_DISCLOSURE_POLICY.md`).
- [x] **F** Approval to create a private GitHub remote and push a CI branch: approved and done (`GITHUB_UPLOAD_AND_DESKTOP_SETUP_REPORT.md`).
- [ ] **F** Approval to publish anything.

## B. Engineering
- [x] Navigation-lock bypass fixed (M5-SEC-01, `07847eb`). Rust tests pass on the RC sources.
- [x] FFmpeg with complete Corresponding Source:
  - reproducible build from pinned, verified sources (`infrastructure/ffmpeg`);
  - archive created, verified and rebuilt from itself (`FFMPEG_SOURCE_DISTRIBUTION.md`);
  - bundled in the RC (`51184335…`).
- [x] The 5 crates without licence files: texts from the upstream repository at the published commit. The WebView2 SDK loader was identified and its licence shipped. Inventory: 0 components need review (`RUST_DEPENDENCY_LICENCES.md`).
- [x] Licence collector can no longer drop files silently on long Windows paths (`b2841ab`).
- [x] Orphaned scratch (copies of user files) after a killed process is now cleaned up (`942e94b`).
- [x] M5-DESK-01 investigated: probable harness false positive, fixed (`6103526`). 62 RC runs clean.
- [x] Encrypted RAR with known password; Windows 7-Zip 26.06 tested (`ADDITIONAL_VERIFICATION_REPORT.md`).
- [x] Uninstall data: the opt-in "Delete the application data" box is tested on the RC and documented.
- [x] CI workflow completed and hardened; linted; commands validated locally (`CI_VERIFICATION_REPORT.md`).
- [x] **Hosted CI green**: run 46838848665, 8/8 jobs on commit `6fcb7bd` (`docs/release/evidence/ci/`).
- [ ] Finalise `SOURCE-OFFER.txt` (remove DRAFT; real download location and contact).
- [ ] Tag `v0.1.0` and produce the OpenConvert source archive (`SOURCE-DISTRIBUTION.md` §1).
- [ ] If B or C of the codec review is chosen: rebuild FFmpeg / the installer accordingly and re-run section C.

## C. Verification done on the release candidate (`7f4d0471…`, commit `b2841ab`)
- [x] Host suite (Windows, self-built FFmpeg, Windows 7-Zip): 247 passed, 0 failed, 22 skipped; ruff clean; coverage 80%.
- [x] Container suite (fresh image): 235 passed, 34 skipped. RAR evaluation image: 38/38. PostgreSQL: 6/6.
- [x] Web: build, Vitest 14/14, Playwright 12/12.
- [x] Installer contents inspected without installing:
  - bundled FFmpeg = BUILDINFO;
  - 517 licence files;
  - 5 crate texts + SOURCE.txt;
  - WebView2 SDK texts.
- [x] Normal install through Explorer. Run 1 had a test-expectation FAIL (old GPLv3 file name); a clean reinstall passed 10/10, including "installed FFmpeg matches its BUILDINFO".
- [x] Installed-app checks 2/2; shutdown soak 30/30 (second run, after a criterion fix in the first).
- [x] Manual: the UI loads through the navigation lock; the engines page shows FFmpeg 7.1.5-openconvert; interactive uninstall with "Delete the application data" removes everything.
- [x] All previous installers and checksums kept (`dist/desktop/`: previous-m4, m5-prefix, m5-navfix, rc0-superseded).
- [ ] Not repeated on the RC: the elevated firewall offline test (M5 ran it on an earlier build; the RC's FFmpeg has no network protocols at all).

## D. Release-day steps (after A and B)
- [ ] Bump the version where needed; move CHANGELOG "Unreleased" to `0.1.0 – <date>`.
- [ ] Build from a clean checkout of the tag, in CI. The FFmpeg hash must equal `infrastructure/ffmpeg/ffmpeg.exe.sha256`.
- [ ] Sign, if chosen; record the checksum of the final file.
- [ ] Publish the installer, the OpenConvert source, the FFmpeg Corresponding Source archive, `SHA256SUMS.txt`, notices and SOURCE-OFFER together.
- [ ] Enable private vulnerability reporting; update `SECURITY.md` "Supported versions".
