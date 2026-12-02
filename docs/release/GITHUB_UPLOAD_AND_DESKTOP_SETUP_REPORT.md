# GitHub upload and Windows Desktop setup report

**Date:** 2026-12-01 · **Scope:**
- upload the existing OpenConvert repository to a private GitHub repository;
- run hosted CI for the first time;
- create Windows Desktop shortcuts.

Nothing was made public, nothing was pushed to `main`, no release was created, and no force-push was used.

## 1. Local project
| Item | Value |
|---|---|
| Searched first | `%USERPROFILE%\Desktop\OpenConvert`: **not present**. `%USERPROFILE%\OneDrive\Desktop\OpenConvert`: **not present**. The only Git repository directly on the Desktop is `APPFORGE_FINAL`, an unrelated project |
| Actual project location | The working folder the Claude desktop app created for the session in which OpenConvert was built (under `%LOCALAPPDATA%\Claude-Data\…\scratch-workspaces\…`). It is **not** a new folder: it holds the full history (M1 → M5 closure). At the founder's request it is being copied to **`%USERPROFILE%\Desktop\OpenConvert`** (section 4) |
| Identity checks | `.git` present; `pyproject.toml`; `apps/desktop/src-tauri/Cargo.toml`; `packages/core`, `apps/server`, `apps/web`; M3/M4 test reports; M5 readiness and closure reports; 29 commits including M3 `2b20288`, M4 `fa62551`, M5 `dffb27c`, M5 closure `b2841ab` and `59af190` |
| Starting state | Branch `main` at **`59af190`**, working tree **clean**, **no remotes** |
| Final state | Branch `ci/m5-first-run` (local, tracking `origin/ci/m5-first-run`). Last code commit `6fcb7bd` (CI green), followed by the report commit. Working tree clean after it. Local `main` is unchanged at `59af190` |

### Pre-upload inspection
| Check | Result |
|---|---|
| Commit identities (all 29 commits) | All `OpenConvert <noreply@openconvert.invalid>`; no personal names or emails |
| Secrets scan, **entire history** (AWS/GitHub/Slack/OpenAI/Google key formats, private-key blocks) | **None found** |
| Password/token assignments, entire history | Only test values (`test-pass`, `t0ken-xyz`, `launch-token`, documented fixture passwords) |
| Personal-data scan, entire history | No personal data. The matches were "balance"/"balanced" in FFmpeg capability lists and code, and the rarfile author's email inside its ISC licence text, which the licence requires us to keep |
| Key/cert/`.env` files tracked | Only `.env.example`: a template with placeholders, no secrets |
| Size | 252 tracked files, 638 KB packed; largest blob 150 KB (`icon.icns`). No binaries from `dist/` or `build/` |
| Ignore rules | Exclude only generated or local material. No tracked or needed file is shadowed: every file CI needs is tracked (workflow, Dockerfiles, lockfiles, FFmpeg build recipe, licences, notices) |

## 2. GitHub
| Item | Value |
|---|---|
| Repository | https://github.com/Ashwinlance/OpenConvert |
| Visibility | **Private**, verified 3 ways: (1) GitHub API `"private": true, "visibility": "private"` (authenticated); (2) anonymous `git ls-remote` refused while a public control repo answered; (3) anonymous API returns 404 |
| Authentication | The existing Git Credential Manager credential for the `Ashwinlance` account. Never printed or written to disk; the API helper passed it only as an HTTPS header to api.github.com |
| Remote | `origin` → `https://github.com/Ashwinlance/OpenConvert.git` (new; there was no remote before) |
| Branch | `ci/m5-first-run`. GitHub made it the default branch because it was the first branch pushed. **No `main` branch exists on GitHub** |
| Pushes | `59af190` (all 29 commits, new branch), then fast-forwards only: `..532c677`, `..fe1fabd`, `..4796a1c`, `..6fcb7bd`, and the report commit. **No force-push** |
| Commits added during this task | `ceb1d67` declare `@types/node`; `532c677` macOS runner `macos-15`; `fe1fabd` macOS memory cap (strict xfail + KI-016); `74dba89` `cargo fetch --locked` in the licence collector; `4796a1c` 1 CPU per Compose worker in CI; `6fcb7bd` PDFium as a declared desktop build dependency; plus the report commit (marked `[skip ci]`: documentation and evidence only, so no extra 35-minute run) |

### Upload summary
The whole tracked project was uploaded:
- application code (`packages/core`, `apps/server`, `apps/web`) and the desktop app (`apps/desktop`: Tauri/Rust shell, sidecar, build script);
- Docker and Compose configuration, and `infrastructure/` (wheelhouse, licence collector and texts, FFmpeg reproducible build);
- tests and fixtures, and `.github/workflows/ci.yml`;
- README, CHANGELOG, SECURITY, SUPPORT, LICENSE, THIRD_PARTY_NOTICES, SOURCE-OFFER, RELEASE_CHECKLIST;
- all docs: research, architecture, planning, the M1–M4 test reports, M5 reports and evidence, release documents, inventories;
- lockfiles (`package-lock.json` ×2, `Cargo.lock`, `sources.lock.json`).

### Intentionally not uploaded
None of these are tracked in git; they were already excluded by `.gitignore`.

| Excluded | Reason |
|---|---|
| `dist/`: 5 installers (`OpenConvert_0.1.0_x64-setup.exe`: RC `7f4d0471…`, m5-navfix, m5-prefix, previous-m4, rc0-superseded) and the FFmpeg Corresponding Source archive (`9e9ac584…`) | Release binaries stay out of the source branch. They remain **locally** with their `SHA256SUMS.txt`. The FFmpeg source archive is regenerated and uploaded as an artifact by the `ffmpeg-win64` CI job |
| `build/`, `apps/web/dist/`, `*.egg-info`, `node_modules/`, `.coverage`, `.ruff_cache/`, `__pycache__/`, `apps/web/e2e/.fixtures/` (generated by Playwright's setup) | Generated or caches |
| `.claude/` | Local tool settings |
| `.env` (none exists) | Secrets: never committed |
| Docker images (`openconvert:test`, `openconvert:dev`, `openconvert:rar-eval` with **non-free** 7zip-rar) | Local evaluation only. Never pushed to any registry |
| FFmpeg upstream sources and build output (in `%TEMP%\ocff`) | Fetched and verified by `fetch_sources.py`; CI rebuilds them |

## 3. CI (GitHub Actions)
### 3.1 Runs
| Run | Commit | Result | Notes |
|---|---|---|---|
| [46608401755](https://github.com/Ashwinlance/OpenConvert/actions/runs/46608401755) | `59af190` | **failure** | Passed: core+server ubuntu-24.04 and windows-2022, PostgreSQL, **FFmpeg from source** (18 min; the binary hash check passed on GitHub's runner, so the shipped FFmpeg was independently reproduced). Failed: web, type-check (`process` not found: `@types/node` was never declared; locally a stray copy in the home folder hid this). Cancelled: macOS (GitHub retired the `macos-14` image). Skipped: docker, desktop (they depend on web) |
| [46668223464](https://github.com/Ashwinlance/OpenConvert/actions/runs/46668223464) | `532c677` | **failure** (superseded) | Web type-check and Vitest (14/14) passed. Playwright step failed **before running tests**: Ubuntu mirror `security.ubuntu.com` timed out while installing Chromium's system packages (infrastructure). macOS: 210 passed, 58 skipped, **1 failed** (`test_sandbox_memory_limit`: macOS does not enforce `RLIMIT_AS`, a real product limitation, now KI-016). Ubuntu, Windows and PostgreSQL passed |
| [46670995838](https://github.com/Ashwinlance/OpenConvert/actions/runs/46670995838) | `fe1fabd` | **failure** | 6/8 passed (web incl. Playwright 12/12, macOS with 1 strict XFAIL). Failed: **self-host**: the in-image suite passed (235 passed, 34 skipped), then `docker compose up` was refused because each worker asks for 4 CPUs and private-repo runners have 2. Failed: **desktop**: the licence collector's `cargo metadata --offline` failed on a fresh runner, because no crates had been downloaded yet (latent bug, masked locally by a warm cargo cache) |
| [46678772334](https://github.com/Ashwinlance/OpenConvert/actions/runs/46678772334) | `4796a1c` | **failure** | 7/8 passed, including the full Compose stack on PostgreSQL. Desktop: the installer built, installed and uninstalled, but the installed-app check failed "bundled engines": **PDFium missing**. The sidecar bundles whatever is importable on the build machine; `pypdfium2` was installed locally but not in CI |
| [**46838848665**](https://github.com/Ashwinlance/OpenConvert/actions/runs/46838848665) | **`6fcb7bd`** | **success, 8/8 jobs** | Final run, section 3.2 |

### 3.2 Final run
**Run [46838848665](https://github.com/Ashwinlance/OpenConvert/actions/runs/46838848665). GitHub reports `status: completed`, `conclusion: success`** for commit `6fcb7bde0dddf4739c816dbeff424c1fa6f5b9bf`, run 2026-12-02 08:10–08:45 UTC.

| Job | Result | Details (from the job logs and JUnit reports) |
|---|---|---|
| core + server (ubuntu-24.04) | **passed** | ruff clean; pytest **248 passed, 21 skipped, 0 failed**, coverage 79%; engine spike 39/39. The runner's 7-Zip has RAR codecs, so the full RAR suite ran |
| core + server (windows-2022) | **passed** | pytest **248 passed, 21 skipped, 0 failed**, coverage 80%; spike 39/39. The runner's official 7-Zip ran the RAR suite |
| core + server (macos-15) | **passed** | pytest **210 passed, 58 skipped, 1 xfailed** (KI-016, strict), 0 failed; coverage 76%; spike 39/39. No RAR codec on that runner (33 RAR skips) |
| PostgreSQL store | **passed** | 6/6 against a throwaway `postgres:17.2-alpine` service container |
| web UI + end-to-end | **passed** | type-check + build; Vitest **14/14**; Playwright **12/12** |
| self-host image + compose | **passed** | in-image suite **235 passed, 34 skipped** (269 tests, 0 failures); Compose stack on PostgreSQL with 3 workers: smoke test 6/6 (LibreOffice DOCX→PDF/ODT, Pillow PNG→WebP); multi-worker tests 6/6; isolation probes: "egress blocked", "rootfs read-only" |
| FFmpeg from source | **passed** | Built from the pinned sources on GitHub's runner: `ffmpeg.exe` **`51184335…`** (equal to `ffmpeg.exe.sha256` and to the binary in the local RC). Corresponding Source archive **`9e9ac584…`**, identical to the local one; self-verification passed |
| desktop app (Windows) | **passed** | Installer built with that FFmpeg; Rust tests 2/2. Install stage 9/9 + "installed FFmpeg matches its BUILDINFO"; installed-app check 13/13 (engines incl. PDFium; WebP/MP3/PDF conversions; loopback only; close 0.4 s; crash 0.5 s); uninstall 5/5. The CI-built installer (`c0121021…`) is **not** byte-identical to the local RC (`7f4d0471…`); installer-level reproducibility is not claimed |

**Skipped tests are skips, not passes.** They are: LibreOffice 8, Calibre 7, Ghostscript 2, OCRmyPDF 2, qpdf 1 (engines not installed on the bare runners, all exercised in the self-host job); PostgreSQL URL 1 (run in its own job); and on macOS, no RAR codec 33 and no 7-Zip 4.

**Evidence:** `docs/release/evidence/ci/run-46838848665/` holds the full logs of all 8 jobs, the JUnit XML of every suite and the coverage XML. Artifacts kept on GitHub: Windows installer, FFmpeg build, FFmpeg Corresponding Source, and the reports.

### 3.3 Fixes made, and what was not changed
- **`@types/node` declared** (pinned 24.19.4, lockfile with registry integrity). A real missing dependency. No test changed.
- **`macos-14` → `macos-15`.** CI configuration: the runner image was retired.
- **macOS memory limit: strict xfail on macOS only**, plus documentation (KI-016). The product cannot enforce the limit on macOS, and that is now visible as XFAIL and in the limitations list, not hidden as a pass. The test is unchanged and strict on Linux and Windows. A real fix (a memory watchdog on macOS) is a founder decision.
- **Licence collector runs `cargo fetch --locked`** before `cargo metadata --offline` (`74dba89`). A real bug: any fresh machine failed.
- **One CPU per Compose worker in CI** (`4796a1c`). CI sizing for 2-CPU runners; the product default is unchanged.
- **PDFium declared for the desktop build** (`6fcb7bd`). CI installs the pinned `pypdfium2==4.30.0`, and `build.py` now refuses to build an installer without it (a real bug: the bundle depended on the build machine).
- **Not changed:** the Playwright mirror timeout (transient; passed on re-run) and every other test.

## 4. Windows Desktop
| Item | Result |
|---|---|
| App installed? | It was **not** installed (it had been removed during the release-candidate uninstall test). Reported to the founder, who approved installing the RC |
| Installation | `OpenConvert_0.1.0_x64-setup.exe` RC, SHA-256 `7f4d0471…` (verified before install). Silent per-user install launched through Explorer: exit code 0. Installed FFmpeg = `51184335…` |
| Application shortcut | `%USERPROFILE%\Desktop\OpenConvert.lnk`, created by the official installer (no duplicate made). Target `%USERPROFILE%\AppData\Local\OpenConvert\openconvert.exe` (exists); working directory the install folder; icon `,0`, i.e. the executable's own icon. All 6 images in the exe's icon resource are byte-identical to the repo's `apps/desktop/src-tauri/icons/icon.ico`. The Start-menu shortcut is identical |
| Launch test | Opened **through the Desktop shortcut** (via Explorer): `openconvert.exe` and `openconvert-sidecar.exe` started; the window titled "OpenConvert" showed the full interface; the sidecar log shows the UI being served. Closed normally afterwards: 0 processes left |
| Project shortcut | `%USERPROFILE%\Desktop\OpenConvert Project.lnk` → folder `%USERPROFILE%\Desktop\OpenConvert` (shortcut verified: target is that folder) |
| Project folder move | The founder chose to move the project to `Desktop\OpenConvert`. The Claude app copies the project there **after this session's turn ends**, so its arrival could not be verified in this report. Check that the folder contains `.git`, `apps\`, `packages\` and `docs\` (and `dist\` with the installers); then `git status` there should show branch `ci/m5-first-run` and a clean tree |

## 5. Remaining issues
- **CI is green** on `6fcb7bd`. The report commit itself skips CI (documentation only).
- **macOS memory cap (KI-016)**: a product limitation found by CI. Needs a decision: implement a watchdog, or declare macOS unsupported for running the core and server.
- **Default branch on GitHub** is `ci/m5-first-run`, because it was the only branch. When a `main` branch is created later (with the founder's approval), switch the default in the repository settings.
- **Desktop project copy**: performed by the app after this turn; verify as described in section 4.
- **Local installers** live only on this PC (in `dist/`, not in git). Keep them, or attach them to a private release only when the founder decides.
- The release-readiness blockers from the M5 closure report are unchanged: codec patents, trademark, signing, contact addresses and source hosting.
