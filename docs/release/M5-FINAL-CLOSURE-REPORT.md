# M5 final closure report

**Project:** OpenConvert 0.1.0 · **Period:** 2026-11-27 → 2026-12-01 · **Branch:** `main`, local only. **Nothing was pushed, published or announced.**

## Final recommendation: **NOT READY**

All engineering work that can be done without outside parties is done and verified, but three critical requirements are still unresolved:
- **codec patent clearance** (legal);
- **hosted CI** (needs permission to push);
- **source hosting and contact addresses** (founder).

This report does not claim legal compliance.

The release becomes **CONDITIONALLY READY** when:
1. IP counsel has answered `CODEC_PATENT_REVIEW.md` §6, and the founder has chosen option A, B or C (any rebuild done);
2. a hosted CI run on a private branch is green;
3. the source archive is hosted and the placeholders are replaced;
4. trademark advice has been received, with the name kept or replaced;
5. the founder has decided on signing.

It becomes **READY** only after counsel confirms items 1 and 3 and the founder approves publication.

**Final release-candidate installer:** `dist/desktop/OpenConvert_0.1.0_x64-setup.exe`, 35,821,149 bytes. Built from commit `b2841ab`.
**SHA-256 `7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020`**

---

## 1. Initial repository state (2026-11-27)
- `main` at `dffb27c`, clean working tree, no git remote, no `gh` CLI.
- Installer `0c555869…`; `dist/desktop/m5-prefix/` (`78f29c09…`); `dist/desktop/previous-m4/` (`579a2508…`). All checksums verified.
- Bundled FFmpeg: gyan.dev 7.1 essentials via imageio-ffmpeg (`2ce797a0…`).

## 2. Work completed, by workstream
| WS | Work | Status |
|---|---|---|
| 1 FFmpeg source | Proved the previous binary is gyan.dev's (byte-identical), but its complete source cannot be obtained. Built a reproducible replacement from 12 verified upstream sources, with complete Corresponding Source. It reproduces byte for byte across 5 independent builds, including two from the source archive alone (the final archive among them) | **RESOLVED** (engineering). Hosting **BLOCKED** (founder); ⚖ details for counsel |
| 2 Codec patents | Capability inventory from the binaries, patent-pool associations with sources, India enforcement context, options A/B/C, interim configuration, 9 questions for counsel | **BLOCKED** (IP counsel and founder) |
| 3 Crate licences | Texts for 5 crates from the upstream repos at the exact published commits; WebView2 SDK loader discovered and its licence shipped; inventory review needed: 0; verified inside the installer | **RESOLVED** |
| 4 CI | Workflow completed and hardened (pinned SHAs and toolchains, reports, PostgreSQL job, FFmpeg job, install/check/uninstall); actionlint clean; job commands validated locally | **INCOMPLETE**: no hosted run (needs permission for a remote) |
| 5 Trademark | WIPO GBD searches; USPTO and IP India could not be searched from here; several same-field projects named "OpenConvert" | **BLOCKED** (trademark professional, founder) |
| 6 Code signing | Options compared from current sources; provisional unsigned-with-checksums policy | **BLOCKED** (founder decision) |
| 7 Contact | SECURITY.md, SUPPORT.md and a disclosure policy, with placeholders only | **BLOCKED** (founder creates addresses) |
| 8 Test gaps | Slow shutdown: probable harness false positive, fixed, 62 clean runs. Encrypted RAR (known password) and Windows 7-Zip: PASS. Uninstall cleanup option verified. **Two product defects found and fixed** (orphaned scratch; silent licence-file drop) | **RESOLVED** (slow-shutdown root cause *probable*) |
| 9 Release candidate | Rebuilt; licences and FFmpeg correspondence verified inside the installer; installed-app, browser, Docker, PostgreSQL and RAR tests re-run; normal install and uninstall verified; checksums recorded; old installers kept | **RESOLVED** (with the firewall test not repeated, §6) |

## 3. Root causes of defects found during closure
| Defect | Root cause | Fix |
|---|---|---|
| Orphaned working copies of user files after a killed conversion | The runner deletes scratch in `finally`, which cannot run when the process is killed. Nothing swept `scratch/` | `942e94b`: desktop startup clears scratch; janitor removes entries older than max(2 × timeout, 6 h). Tests + soak verified |
| `webview2-com-macros-0.8.1/SOURCE.txt` missing from the first RC (`d264a493…`) | Its full path in this deep checkout is over 260 characters; Python reported it as absent; the collector skipped missing files silently | `b2841ab`: extended-length paths; the build stops if a supplied licence file is not copied. The first RC is kept in `dist/desktop/rc0-superseded/` |
| M5-DESK-01 (original slow-shutdown failure) | **Probable:** the harness matched processes by name (`ffmpeg*`, `openconvert*`) and counted two processes the test never started | `6103526`: match by install-folder path; refuse to start if already running |
| Two 7-Zip tests failed with Windows 7-Zip | The test fixture replaced the engine's resolved 7-Zip path with `shutil.which("7z")` | `d7f3ff5` |
| RAR Unicode test expected the Linux outcome | Linux 7-Zip does not report a RAR4 Unix symlink; Windows 7-Zip does, and OpenConvert then (correctly) refuses the archive | `c656982`: the test accepts only the two safe outcomes |
| Source-archive `.sha256` unreadable by `sha256sum -c` | Written with CRLF on Windows | `2223c6e` |
| Install check FAIL on the RC (run 1) | The test still expected the old FFmpeg GPLv3 file name | `tests/desktop/normal_install_check.ps1` updated (this commit); reinstall 10/10 |
| Soak scratch check 2 FAIL (soak run 1) | The criterion counted the new scratch of a job re-run by restart recovery | `shutdown_soak.py` checks the killed job's own folders (this commit); run 2 30/30 |
| PE timestamp made FFmpeg builds differ by 4 bytes | `strip` writes the build time into the PE header | `pe_normalize.py` (`644bf09`); verified with Windows `MapFileAndCheckSumW` |

## 4. Files changed (dffb27c → HEAD)
- **New:**
  - `infrastructure/ffmpeg/`: Dockerfile, build.sh, mingw-w64.cmake, sources.lock.json, fetch_sources.py, make_source_bundle.py, pe_normalize.py, apt_https_relay.py, README.md, ffmpeg.exe.sha256;
  - `infrastructure/licenses/texts/crates/*` (5);
  - `infrastructure/licenses/texts/webview2-sdk-1.0.3800.47/`;
  - `tests/fixtures/rar/encrypted/` (5 fixtures, COPYING.rarfile, PROVENANCE.md);
  - `tests/desktop/shutdown_soak.py`;
  - `SUPPORT.md`;
  - `docs/release/`: FFMPEG_SOURCE_DISTRIBUTION, CODEC_PATENT_REVIEW, RUST_DEPENDENCY_LICENCES, CI_VERIFICATION_REPORT, TRADEMARK_REVIEW, CODE_SIGNING_POLICY, CONTACT_AND_DISCLOSURE_POLICY, ADDITIONAL_VERIFICATION_REPORT and this report; `inventory/ffmpeg-capabilities-*.txt`; `evidence/closure/`.
- **Changed:**
  - `apps/desktop/build.py` (bundles the self-built FFmpeg, verified against BUILDINFO);
  - `infrastructure/licenses/collect_desktop.py`;
  - `apps/server/.../app.py`, `worker_pool.py` (scratch cleanup);
  - `.github/workflows/ci.yml`;
  - tests (`test_rar_archives.py`, `test_m3_engines.py`, `test_api.py`, `desktop_check.py`, `normal_install_check.ps1`);
  - `.gitattributes`;
  - THIRD_PARTY_NOTICES.md, SOURCE-OFFER.txt, SECURITY.md, CHANGELOG.md, PROJECT_STATUS.md, RELEASE_CHECKLIST.md;
  - docs/deployment/desktop.md, LICENSING-REVIEW.md, SOURCE-DISTRIBUTION.md, KNOWN-LIMITATIONS.md;
  - `docs/release/inventory/desktop-components.{json,md}` (regenerated: 275 components, 0 need review).

## 5. Commits created (local only)
`c656982`, `942e94b`, `6103526`, `644bf09`, `e2fce67`, `41e029d`, `d32c56c`, `b6330c0`, `0b3d473`, `cd69f41`, `b2841ab`, `d7f3ff5`, `2223c6e`, `23bdbf5` (soak test, updated install check), `4ddec1f` (this report and the release documents), and a one-line correction of this list. Note: the message of `d7f3ff5` also announces the `.sha256` line-ending fix, but that change only landed in `2223c6e`. Both messages say so.

## 6. All test results
| # | Test | Environment | Result |
|---|---|---|---|
| 1 | ruff (CI scope) | Windows host | PASS |
| 2 | Host pytest, final, with self-built FFmpeg + Windows 7-Zip | Windows host, commit `d7f3ff5` | **247 passed, 0 failed, 22 skipped**. Skips: LibreOffice 8, Calibre 7, Ghostscript 2, OCRmyPDF 2, qpdf 1 (not installed); symlink creation needs a privilege, 1; PostgreSQL URL not set, 1. Coverage 80% |
| 2a | Same, before the fixture fix | same | 245 passed, **2 failed** (`test_extract_7z`, `test_encrypted_7z_and_zip`: fixture defect, §3), 22 skipped |
| 2b | Host pytest with self-built FFmpeg (no 7-Zip) | Windows host | 211 passed, 58 skipped, 0 failed |
| 3 | FFmpeg engine tests with self-built FFmpeg | Windows host | 21/21 PASS; engine reports `7.1.5-openconvert`; same 6 operations / 5 video / 6 audio codecs as the previous binary |
| 4 | Container suite, fresh test image | Docker (Debian 13) | **235 passed, 34 skipped, 0 failed**. Skips: no RAR codec, 33; PostgreSQL URL not set, 1 (run separately: #6) |
| 5 | RAR suite, evaluation image with non-free `7zip-rar` 25.00, as user `oc` | Docker | **38/38 PASS** |
| 6 | PostgreSQL multi-worker tests, throwaway `postgres:17.2-alpine` | Docker | **6/6 PASS**; no containers left |
| 7 | RAR suite with official **Windows 7-Zip 26.06** | Windows host | **38/38 PASS** (after the Unicode test fix; first run 37 passed, 1 failed: §3) |
| 8 | SharpCompress encrypted RAR4/RAR5 (one-off, not committed) | Windows, OpenConvert runner + 7-Zip 26.06 | 12/12 correct (right password extracts, content equal to 7-Zip's; missing → `password_required`; wrong → `wrong_password`) |
| 9 | Scratch-cleanup unit tests | Windows host | 4/4 PASS (janitor/desktop selection) |
| 10 | Web build, Vitest, Playwright | Windows host | build PASS; Vitest **14/14**; Playwright **12/12**. The CI reporter commands also produced JUnit and HTML |
| 11 | actionlint 1.7.4 | Docker | PASS |
| 12 | FFmpeg reproducibility | Docker | Builds 1–3: `51184335…` after normalisation (raw builds 1 and 2 differed only in the PE timestamp/checksum, 4 bytes). Build 4, from source archive `b9b30b96…`, `--no-cache`: **`51184335…`**. Build 5, from the **final** archive `9e9ac584…`, `--no-cache`: **`51184335…`** |
| 13 | Source archive | Windows | Created twice, identical (`9e9ac584…`); self-verification of 17 upstream files + build files + licences PASS; `sha256sum -c` PASS |
| 14 | Rust unit tests (navigation lock) on the RC sources | Windows | **2/2 PASS** |
| 15 | RC installer contents, unpacked without installing | Windows | FFmpeg = `51184335…`; 517 licence files; 245 crate folders, none empty; 5 crate texts + SOURCE.txt byte-identical to the repo; WebView2 SDK texts; notices identical to the repo |
| 16 | Normal install via Explorer, RC run 1 | Windows | 9 PASS, **1 FAIL** (test expected the old GPLv3 file name, §3) |
| 17 | Silent uninstall | Windows | 5/5 PASS |
| 18 | Clean reinstall with updated check | Windows | **10/10 PASS**, including "installed FFmpeg matches its BUILDINFO" |
| 19 | Installed-app check (13 checks) × 2 | Windows | **2/2 PASS** (close 0.6 s; crash 0.7 / 0.9 s; scratch cleaned; loopback only) |
| 20 | Shutdown soak run 1, 30 cycles | Windows | Processes 30/30 PASS (slowest 1.79 s); scratch criterion **2 FAIL** (criterion defect, §3) |
| 21 | Shutdown soak run 2, 30 cycles | Windows | **30/30 PASS** (slowest 3.33 s; every killed job's scratch removed) |
| 22 | Manual window check | Windows | UI loads through the navigation lock; engines page shows `ffmpeg 7.1.5-openconvert`; normal close leaves 0 processes. The X-button click itself did not land (desktop had focus); a window-close message was used instead |
| 23 | Interactive uninstall with "Delete the application data" | Windows | **PASS**: everything removed (494 data files incl. 34 user files), Downloads untouched |
| 24 | Firewall offline test | — | **Not repeated on the RC** (needs elevation). M5 passed it on an earlier build. The RC's FFmpeg has no network protocols |
| 25 | Retained installers' checksums | Windows | previous-m4, m5-prefix, m5-navfix and rc0-superseded all **OK** |

Raw evidence: `docs/release/evidence/closure/`. Earlier M5 evidence is unchanged in `docs/release/evidence/`.

## 7. FFmpeg source distribution status
**RESOLVED (engineering), BLOCKED (hosting and legal).**
- Binary: `51184335…`.
- Corresponding Source archive: `openconvert-ffmpeg-7.1.5-win64-source.tar`, **`9e9ac5849ed191a85d43d78095ac5f1e4c02efbb228a3fc712c0159332bf51bc`**.

Details: `FFMPEG_SOURCE_DISTRIBUTION.md`.

## 8. Codec patent review status
**BLOCKED.** Interim position: don't publish binaries; keep the minimised build; prepare option B/C switches once counsel answers. `CODEC_PATENT_REVIEW.md`.

## 9. Rust dependency licence status
**RESOLVED.** 245/245 crates have licence text. WebView2 SDK loader licence added. `RUST_DEPENDENCY_LICENCES.md`.

## 10. CI execution status
**INCOMPLETE.** No hosted run. Workflow URL and run ID: none. Steps and risks: `CI_VERIFICATION_REPORT.md` §3.

## 11. Trademark status
**BLOCKED.** This is a preliminary search only: WIPO found expired "INTELLASERT OPENCONVERT" marks, and several active same-field projects use the name. USPTO and IP India could not be searched from here (bot challenge; OTP login with CAPTCHA). `TRADEMARK_REVIEW.md`.

## 12. Code signing decision
**BLOCKED (founder).** Recommendation:
1. The first release unsigned, under the documented checksum policy.
2. Then SignPath Foundation (needs an existing release) or Certum OSS.
3. Azure Artifact Signing only if the signing identity is eligible (organisations: US, CA, EU, UK; individuals: US, CA).

`CODE_SIGNING_POLICY.md`.

## 13. Public contact status
**BLOCKED (founder).** Placeholders only: `<SECURITY-CONTACT>`, `<PROJECT-CONTACT>`, `<SOURCE-DOWNLOAD-LOCATION>`. No personal details are published. `CONTACT_AND_DISCLOSURE_POLICY.md`.

## 14. Remaining limitations
See `KNOWN-LIMITATIONS.md`. Most important:
- unsigned installer;
- codec patents not cleared;
- CI never run on GitHub;
- uninstall keeps data unless the user opts in;
- RAR only with a RAR-capable 7-Zip;
- M5-DESK-01 root cause probable, not proven;
- Docker image source arrangement open;
- firewall test not repeated on the RC.

## 15. Required founder decisions
1. Engage IP counsel. Choose the codec strategy (A/B/C).
2. Engage a trademark professional (India first). Keep or replace the name.
3. Choose the signing approach and budget.
4. Create the project contact addresses (after the name/domain decision).
5. **Approve creating a private GitHub repository and pushing a CI branch** (exact commands in `CI_VERIFICATION_REPORT.md` §3).
6. Decide where the installer and the source archives will be hosted.
7. Whether any official image includes non-free `7zip-rar`.
8. Optional product changes for residual data: shorter desktop retention, or a "Clear my data" button.

## 16. Evidence references
| Topic | Evidence |
|---|---|
| RC tests | `docs/release/evidence/closure/rc-install-check-uninstall-results.md`, `rc-desktop_check-run{1,2}.txt`, `rc-shutdown-soak-run{1-criterion-defect,2}.txt`, `rc-cargo-test.txt` |
| Docker, RAR and PostgreSQL runs | `docs/release/evidence/closure/docker-container-rar-postgres.txt` |
| FFmpeg build | `docs/release/evidence/closure/ffmpeg-BUILDINFO.txt`, `ffmpeg-reproducibility-normalisation.txt` |
| Windows 7-Zip encrypted RAR | `docs/release/evidence/closure/windows-7zip-sharpcompress-encrypted-rar.txt` |
| Inventories | `docs/release/inventory/desktop-components.{md,json}`, `ffmpeg-capabilities-*.txt` |
| Source provenance | `infrastructure/ffmpeg/sources.lock.json`, `infrastructure/licenses/texts/**/SOURCE.txt`, `tests/fixtures/rar/encrypted/PROVENANCE.md` |

## 17. Exact final installer checksum
```
7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020 *OpenConvert_0.1.0_x64-setup.exe   (35,821,149 bytes, commit b2841ab)
```
Retained for comparison (all verified OK on 2026-12-01):
```
0c555869ed2c10d35eb1f05c8c20932cfc676f1fb63279261b3a06a32827bce0  dist/desktop/m5-navfix/      (M5, navigation-lock fix)
d264a493ac79aa382b42e5fa2eecb21dae8f613e46919a10911d73dd8c30143d  dist/desktop/rc0-superseded/ (first closure RC, superseded)
78f29c09f507e06dca7768cb4aff8835718183197dc8bbe389e918f696513595  dist/desktop/m5-prefix/
579a250855381d8bf16f743c063f35d69e0e06b0326761eb7bd7e4bc36518c75  dist/desktop/previous-m4/
```
FFmpeg Corresponding Source:
```
9e9ac5849ed191a85d43d78095ac5f1e4c02efbb228a3fc712c0159332bf51bc *openconvert-ffmpeg-7.1.5-win64-source.tar
```
