# M5: Release Readiness and Independent Verification

> **Superseded on 2026-12-01 by [`M5-FINAL-CLOSURE-REPORT.md`](M5-FINAL-CLOSURE-REPORT.md).** This report is kept unchanged as the record of the 2026-11-26/27 state. Several blockers below have since been resolved: FFmpeg source, crate licences, CI definition, test gaps and the release candidate.


**Project:** OpenConvert 0.1.0 · **Date:** 2026-11-26/27 · **Branch:** `main` (local only, nothing pushed or published)

## Recommendation: **NOT READY**

OpenConvert 0.1.0 should **not** be publicly released yet, in any binary form (Windows installer or Docker image). The software itself works: tests and the real installation passed, with one unexplained failure recorded below. What remains are gates that engineering alone cannot close:

1. ⚖ **The FFmpeg GPL-3.0 Corresponding Source** for the bundled binary is not available or hosted. `SOURCE-OFFER.txt` is a draft. As we read the licence, distributing the installer without it would not meet that obligation. That reading needs confirmation by counsel.
2. ⚖ **The codec patent policy** (ADR-010) is undecided for both the installer and the image.
3. ~~The tested installer predates the M5 security fix~~ **Done (2026-11-27):** the installer was rebuilt with M5-SEC-01 (`0c555869…`) and re-verified with a normal install (§3.4a).
4. **CI has never run.** The repository has never been pushed, even privately.
5. **F** The trademark check, code signing and a contact address are open founder decisions.

The release becomes **CONDITIONALLY READY** once item 4 is done and the founder has decided items 1, 2 and 5. Every item is in `RELEASE_CHECKLIST.md`.

---

## 1. Work completed in M5

| Commit | Content |
|---|---|
| `7efe058` | **RAR correction**: the 7-Zip probe offers RAR only when a RAR *decoder* is present. Wrong and missing passwords are detected from the full 7-Zip output. The POSIX sandbox applies each rlimit separately and never raises a hard limit. Real RAR test suite with 17 libarchive 3.7.7 fixtures (BSD-2, `tests/fixtures/rar/PROVENANCE.md` with SHA-256s). |
| `28e7860` | **Licensing**: an inventory generated from the real desktop build (274 components). Licence files, `THIRD_PARTY_NOTICES.md`, a draft `SOURCE-OFFER.txt` and the AGPL text are **shipped in the installer**. Docker inventories cover 643 Debian and 23 Python packages, plus the FFmpeg build configuration. The sidecar excludes unused packages. CI fixes: `-rs`, a coverage gate of 75, ruff scope. |
| `003ad5a` | Reproducible **normal-install / offline-firewall / uninstall** test scripts, plus raw evidence (`docs/release/evidence/`). |
| `07847eb` | **M5-SEC-01 fix**: the WebView navigation lock now compares parsed URLs. Rust unit tests added and run in Windows CI. |
| `c2bd333`, `fe602ad` | Release documents: `RELEASE_CHECKLIST.md`, `LICENSING-REVIEW.md`, `KNOWN-LIMITATIONS.md`, `SOURCE-DISTRIBUTION.md`, CHANGELOG, the install guide, the correction to the M3 report, and status updates. |

**Installer checksums** (`dist/desktop/`, not in git):

| Build | SHA-256 | Bytes | Notes |
|---|---|---|---|
| **M5 final (current `dist/desktop/`)** | `0c555869ed2c10d35eb1f05c8c20932cfc676f1fb63279261b3a06a32827bce0` | 45,425,509 | With licence files **and** M5-SEC-01. Re-verified (§3.4a) |
| M5 pre-fix (kept in `dist/desktop/m5-prefix/`) | `78f29c09f507e06dca7768cb4aff8835718183197dc8bbe389e918f696513595` | 45,417,413 | With licence files, without M5-SEC-01. Tested in §3.4–3.5 |
| M4 (kept for comparison, `dist/desktop/previous-m4/`) | `579a250855381d8bf16f743c063f35d69e0e06b0326761eb7bd7e4bc36518c75` | 47,020,166 | Original M4 installer |

**Scope changes:** all were within M5's verification remit, and none adds a feature. The M5-SEC-01 fix is a security bug fix found during step 4. The founder then approved the rebuild and re-test (§3.4a).

## 2. Claims inspected (Step 1)

| Earlier claim | M5 finding |
|---|---|
| M3: "RAR extraction is offered (Debian's 7-Zip has the codec)" | **Wrong.** The DFSG `7zip` package lists the RAR format but has **no RAR codecs**, so compressed RARs failed with "Sub items Errors". Corrected in code (`7efe058`) and in the M3 report. |
| M3: 227 tests pass in the container | Re-run on a fresh image: **233 passed, 22 skipped** (new RAR tests added; their skips are explained below) |
| M4: "verified on the installed app" | That install was inside the Claude app's MSIX sandbox (AppData virtualised). It has now been **re-verified with a normal Explorer-launched install** (§3.4) |
| M4: offline by connection audit only (KI-015) | **Now verified** with firewall block rules (§3.5) |
| CI "written" | Still **never run**. Linted with actionlint, and every job's commands run locally |

## 3. Tests executed and results

Every run is listed below, including failures and skips. Environment: Windows 11 Home 10.0.26300 x64, Python 3.12, Node 22, Rust 1.100, Docker Desktop 29.8.2.

### 3.1 Host (Windows), the CI "core + server" job's commands
| Check | Result |
|---|---|
| `ruff check packages apps/server tests spikes infrastructure apps/desktop/build.py apps/desktop/sidecar` | **PASS** (clean) |
| `pytest -rs` with coverage | **209 passed, 46 skipped, 0 failed**. Coverage **77%** (gate 75%) |

### 3.2 Web UI, the CI "web" job's commands
| Check | Result |
|---|---|
| `npm run build` (tsc + vite) | **PASS** |
| Vitest | **14/14 PASS** |
| Playwright e2e (real server and engines, desktop and mobile projects) | **12/12 PASS** |

### 3.3 Docker, the CI "self-host" job's commands
| Check | Result |
|---|---|
| Fresh wheelhouse (33 wheels) + `docker build --target test` from the current code | **PASS** (image `sha256:4ac01875…`) |
| Full suite inside the image (`pytest -rs`) | **233 passed, 22 skipped, 0 failed** |
| PostgreSQL tests (`test_multiworker.py`) against a throwaway `postgres:17.2-alpine` | **6/6 PASS**. The container and network were removed afterwards |
| RAR suite in a throwaway evaluation image (test image + Debian non-free `7zip-rar` 25.00), as root | **26/26 PASS** |
| The same suite as the unprivileged `oc` user | **26/26 PASS** |
| Compose stack smoke test and worker isolation probe | **Not re-run in M5.** M3 evidence still stands (no changes to the Compose files or server since) |

### 3.4 Windows desktop: normal installation (Step 2)
Each stage was launched through `explorer.exe`, so it ran as a normal user process outside the Claude app's MSIX virtualisation. Script: `tests/desktop/normal_install_check.ps1`. Raw output: `docs/release/evidence/normal-install-results.md`.

| Run | Stage | Result |
|---|---|---|
| 1 | Fresh install (`/S`, per-user, no elevation): folder, sidecar, licence files (482), shortcut, uninstall key, 146 MB | **9/9 PASS** |
| 2 | Check 1: token, Host guard, UI, engines, PNG→WebP, WAV→MP3, PDF merge, scratch cleanup, loopback-only network | 12 PASS, **2 FAIL**: "close leaves no background processes" and "crash leaves no orphan sidecar" (PIDs 39464 and 34904 still running at 15 s; 4 processes in the audit instead of 2). **M5-DESK-01** |
| 3 | Check 2 (same build, same install) | **14/14 PASS**. Exits after 0.5–0.9 s |
| 4 | Check under firewall block (§3.5) | **14/14 PASS** |
| 5 | Uninstall | **5/5 PASS**. **283 app-data files left, 24 of them user uploads/outputs** (M5-SEC-03) |
| 6 | Reinstall | **9/9 PASS** |
| 7 | Check after deleting app data (first-launch reproduction attempt) | **14/14 PASS**. The failure did not reproduce |
| 8 | Final uninstall | **5/5 PASS**. 213 files left (7 user uploads/outputs) |

### 3.4a Re-test of the rebuilt installer (`0c555869…`, with M5-SEC-01), 2026-11-27
The pre-fix app data folder (test data only) was deleted first, so this was a true fresh install. Raw output: `docs/release/evidence/retest-fixed-installer-results.md`.

| Run | Stage | Result |
|---|---|---|
| R1 | Fresh install through Explorer | **9/9 PASS** (482 licence files, 146 MB) |
| R2 | Check run 1 | **14/14 PASS**. Exits after 0.3 s / 0.4 s |
| R3 | Check run 2 | **14/14 PASS**. Exits after 0.4 s / 0.6 s |
| R4 | Manual check of the window: app started normally through Explorer | **4/4 PASS**: the window leaves the loading page and shows the UI from the local server (so the stricter lock still allows it); in-app pages work; a History download saved `photo.webp` (630 B, RIFF/WEBP) to Downloads; closing with the X button left 0 processes within 1 s |
| R5 | Uninstall | **5/5 PASS**. 234 app-data files left (14 user uploads/outputs): M5-SEC-03 unchanged |

The firewall/offline test (§3.5) was **not repeated** on the rebuilt installer, because it needs a new elevated run and the change does not touch networking. Stage headers show local time with a `Z` suffix; that is a formatting bug in the script's `{0:u}` (the times are IST, not UTC).

**M5-DESK-01 (open, unexplained):** in run 2 two OpenConvert processes outlived the 15-second limit, then exited later. Ruled out: the installer auto-launching the app (0 processes at 0, 3 and 8 s after install), and first-launch state (run 7 passed). They could have been a stray instance from earlier tooling, but that is not proven. `desktop_check.py` now prints the lingering processes' command lines and how long they took to exit, so a recurrence can be diagnosed.

**Manual UI test (installed app):**
- The real Windows file dialog opened from the app. PNG→WebP converted (480×320, verified).
- The result was saved to Downloads with no prompt (RIFF/WEBP, 2,628 bytes).
- The Privacy & engines page lists the missing optional engines in red, with reasons.
- Missing engines are handled gracefully: their tools are not offered. The host suite's 46 skips exercise the same registry path.

### 3.5 Offline test (Step 4)
`tests/desktop/firewall_offline_test.ps1`, elevated. Log: `docs/release/evidence/firewall-offline-test.log`.
- It added two Windows Firewall **outbound Block** rules, one for `openconvert.exe` and one for `openconvert-sidecar.exe` (group `OpenConvert-M5-offline-test`).
- The full installed-app check ran with them active: **14/14 PASS**.
- Both rules were removed in a `finally` block. "0 remaining" was logged and confirmed independently afterwards.
- **Limits of this test:**
  - No positive control: I did not prove that the rules block an outbound attempt.
  - The FFmpeg child process and `msedgewebview2.exe` were not covered, because the approved scope was the two executables.
  - Their offline behaviour rests on other evidence:
    - the connection audit (loopback only);
    - FFmpeg's `-protocol_whitelist file,pipe`;
    - the CSP `default-src 'self'`.

### 3.6 Desktop shell (Rust)
| Check | Result |
|---|---|
| `cargo test --bin openconvert` (new) | **2/2 PASS** |
| Demonstration against the **old** predicate | All 5 lookalike URLs were **accepted**: confirms M5-SEC-01 was real |
| `rustfmt --check` | **Not run**: the rustfmt component is not installed |
| actionlint 1.7.4 on `.github/workflows/ci.yml` | **PASS** |

### 3.7 Archive verification (Step 5), real fixtures, RAR-capable image
**26/26 PASS** (`tests/engines/test_rar_archives.py`):
- extraction of 9 fixtures: RAR5 stored, compressed, BLAKE2, multi-file, solid, many-files and Win32; RAR4 Unicode names and sub-block;
- RAR→ZIP and RAR→7z;
- a RAR disguised under a different extension is detected by its content;
- encrypted RAR (data-encrypted, header-encrypted and partially encrypted):
  - with no password, the result is `PASSWORD_REQUIRED`;
  - with a wrong password, the result is `WRONG_PASSWORD`;
  - the password never appears in the job summary;
  - **successful extraction with the correct password is not tested**, because the fixtures' passwords are not used;
- a truncated RAR5 and garbage after the signature give `INPUT_CORRUPT`;
- a RAR with no end marker either extracts the correct content or fails cleanly;
- RAR5 symlinks and hardlinks are **rejected**;
- backslash-traversal ZIP members are rejected;
- nested ZIPs are not recursed;
- duplicate ZIP names are handled;
- a missing 7-Zip leaves RAR absent from the registry;
- a 7-Zip with the RAR format but no codec is **not** offered RAR.

Existing M1–M3 security tests also pass in both environments: traversal, absolute paths, zip bombs (ratio, member count, total size) and the Pillow pixel bomb.

### 3.8 Skipped tests and why (per environment)
| Environment | Skips | Reasons |
|---|---|---|
| Windows dev PC (host, observed) | 46 | LibreOffice missing: 8 · Calibre: 7 · Ghostscript: 2 · OCRmyPDF/Tesseract: 2 · qpdf: 1 · 7-Zip missing: 4 (7z tests) + 21 (RAR) · `OPENCONVERT_TEST_PG_URL` unset: 1 |
| Docker test image (observed) | 22 | DFSG 7-Zip has no RAR codec: 21 · PostgreSQL URL unset: 1 (run separately, 6/6) |
| RAR evaluation image (observed) | 0 (RAR suite) | |
| CI `core + server` on Ubuntu, Windows and macOS (**expected, never observed**) | about the host's count | Heavy engines are not installed on runners. Whether 7-Zip is present depends on the runner image |
| CI Docker job (**expected**) | 22 | As in the Docker test image. The Compose step covers PostgreSQL |

Nothing is marked as passing artificially. Skips come only from `pytest.skip` when an engine is missing or the PostgreSQL URL is unset. With `-rs`, every reason is printed in the CI logs.

## 4. Security findings (Step 4)

"Observed" means tested in M5. "Code" means verified by reading the code. "Assumed" means neither.

| ID | Area | Finding | Severity | Status |
|---|---|---|---|---|
| **M5-SEC-01** | WebView navigation | `on_navigation` used string prefixes. It accepted `http://127.0.0.1:PORT@evil.example/` (user-info), `http://127.0.0.1:PORT1…/`, `http://tauri.localhost.evil.example/`, `http://tauri.localhost@evil.example/` and `tauri://<any host>` (**observed** against the old predicate). Exploiting it needs a way to trigger navigation from inside the window first. The UI is our own React SPA under CSP `default-src 'self'`, with no remote content and `withGlobalTauri: false`. So it is a broken defence-in-depth layer, not a known end-to-end exploit. | Medium | **Fixed** (`07847eb`, unit tests). Rebuilt installer `0c555869…` re-verified (§3.4a) |
| M5-SEC-02 | Network | The bundled FFmpeg build includes network protocols (GnuTLS, SRT, libssh, ZMQ). Every invocation passes `-protocol_whitelist file` or `file,pipe` and a `file:` input (code). | Low | Mitigated. A self-built FFmpeg without network support is recommended (also helps L-01/L-02) |
| M5-SEC-03 | Privacy / cleanup | The uninstaller leaves `%LOCALAPPDATA%\org.openconvert.desktop`: up to 24 h of working copies of user files and results, the database, the log and the WebView2 profile (**observed**: 283 files, 24 of them user files). The 24 h retention is enforced only while the app runs. | Medium (privacy) | Documented in the install guide and known limitations. An uninstaller "delete my data" option is a founder or engineering choice |
| M5-SEC-04 | Desktop auth | The `OPENCONVERT_DESKTOP_TEST_HANDSHAKE` env var makes the release binary write the port and token to a file of the caller's choice (code). Using it requires controlling the app's environment, which means already running code as the user. | Low | Open. Recommend compiling it only into test builds |
| M5-SEC-05 | Archives | RAR4 symlinks are not flagged by `7z l`. They are extracted as plain files containing the link text, and never followed (**observed**). | Info | Documented |
| M5-SEC-06 | Distribution | The installer is unsigned. Integrity rests on published SHA-256 sums only. | Medium (release) | Founder decision (certificate) |
| M5-DESK-01 | Process cleanup | See §3.4: processes were slow to exit in 1 of 6 automated check runs (0 of 2 on the rebuilt installer). | Low–Medium | Open, unexplained |

**Verified as working (with how):**
- **Desktop authentication** (observed and code):
  - 256-bit random token per launch (`getrandom`, 32 bytes);
  - passed through the environment, not argv;
  - compared in constant time (`hmac.compare_digest`);
  - requests without it get 401.
- **Local server exposure** (observed and code):
  - binds `127.0.0.1` on a random port;
  - the Host allow-list returns 421 for other hosts (DNS rebinding);
  - all endpoints observed under audit were loopback only;
  - other local users can reach the port but not the token (assumed: the token is only in the env and memory of the user's processes).
- **Process isolation** (code, with observed effects):
  - engines start suspended in a Job Object (memory cap 2048 MB, kill-on-close) and are resumed only after joining;
  - a crash of the app removed the sidecar and its workers within 0.9 s (observed);
  - Docker isolation (read-only, `cap_drop ALL`, internal network) relies on the M3 probe evidence and was not re-run.
- **Resource limits** (code, plus unit and security tests):
  - 8 GiB per input, 16 GiB output;
  - 1 h per task;
  - 250 MP images;
  - archives: 10,000 members, 8 GiB total, ratio 100.
  - Not load-tested.
- **Temporary files** (observed): per-job scratch is empty after conversions. Outputs are kept for the retention period (24 h desktop, 1 h server default).

## 5. Licensing findings (Step 6)

The full table is in `docs/release/LICENSING-REVIEW.md` (L-01 to L-14). The component list is in `THIRD_PARTY_NOTICES.md` and `docs/release/inventory/`. **No compliance claim is made.**

| Item | Engineering facts | Review |
|---|---|---|
| Desktop FFmpeg | gyan.dev essentials 7.1, `--enable-gpl --enable-version3`, so **GPL-3.0-or-later**, with many static libraries | ⚖ Corresponding Source not available or hosted (blocker) |
| Docker FFmpeg | Debian 7.1.5, `--enable-gpl` with x264/x265, so **GPL-2.0-or-later** | ⚖ Source availability for the image |
| Ghostscript / Calibre in the image | AGPL-3.0 / GPL-3.0 | ⚖ As above |
| Codec patents | H.264 / HEVC / AAC encoders in both | ⚖ ADR-010 open (blocker) |
| OpenConvert | AGPL-3.0-or-later; engines run as separate processes | ⚖ Confirm the combination view. A hosted-mode source link is missing |
| Rust crates | 245 crates: MIT/Apache mostly, MPL-2.0 (5), Unicode-3.0 | 5 crates without licence files (L-05, engineering, blocker) |
| PyInstaller bootloader | GPL-2.0+ with Bootloader exception | Believed fine |
| RAR | The unRAR licence restriction. The default image has no RAR codec | **F** decide on non-free `7zip-rar` |
| Trademark | Not checked | **F** |

Done in M5:
- licence texts and notices ship in the installer and were verified installed (482 files);
- inventories are generated from real builds;
- licence texts were added for FFmpeg (GPLv3 + LICENSE.md from FFmpeg n7.1) and NSIS (COPYING, 3.08).

## 6. Remaining blockers

| # | Blocker | Owner |
|---|---|---|
| B1 | FFmpeg Corresponding Source plan and hosting (or a self-built / no FFmpeg) | Founder + counsel ⚖ |
| B2 | Codec patent policy (ADR-010) | Founder + counsel ⚖ |
| ~~B3~~ | ~~Rebuild the installer with M5-SEC-01 and re-verify~~ **Done** (`0c555869…`, §3.4a) | Engineering |
| B4 | Add the 5 missing crate licence texts (L-05) | Engineering |
| B5 | First CI run, all jobs green (push to a private remote, which needs founder approval) | Founder approval, then engineering |
| B6 | Trademark check, signing certificate, contact address, final `SOURCE-OFFER.txt` | Founder |
| B7 | If the Docker image will be published: GPL/AGPL source availability for its packages | Founder + counsel ⚖ |

Not blocking, but should be resolved or explicitly accepted:
- M5-DESK-01;
- M5-SEC-03 (uninstall data);
- M5-SEC-04 (test hook in the release binary);
- RAR not available in the default image;
- the History wording on desktop;
- known limitations in `KNOWN-LIMITATIONS.md`.

## 7. How to review this independently
- Evidence: `docs/release/evidence/` (raw outputs, including the failed run).
- Re-run: the commands in §3. The scripts are in `tests/desktop/`. Fixture provenance is in `tests/fixtures/rar/PROVENANCE.md`. The licence inventory comes from `python infrastructure/licenses/collect_desktop.py`.
- Every M5 change is a separate local commit (`git log 28e7860~1..HEAD`).
