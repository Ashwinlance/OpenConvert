# CI verification report

> **Update 2026-12-02: hosted CI has run and is green.** Run [46838848665](https://github.com/Ashwinlance/OpenConvert/actions/runs/46838848665) on private repository `Ashwinlance/OpenConvert`, branch `ci/m5-first-run`, commit `6fcb7bd`: **8/8 jobs passed**. The four earlier runs and their fixes are in `GITHUB_UPLOAD_AND_DESKTOP_SETUP_REPORT.md` §3. The text below is the original pre-run report.

**Status: INCOMPLETE. GitHub Actions has never run.** The repository has no remote, the `gh` CLI is not installed, and pushing requires founder approval. **No hosted workflow run exists, so no hosted run is claimed to pass.** This report records:
- what the workflow contains;
- how it was validated locally;
- the exact steps to obtain a real run.

## 1. Workflow (`.github/workflows/ci.yml`)
| Job | Runner | What it does | Required stage(s) covered |
|---|---|---|---|
| `python` | ubuntu-24.04, windows-2022, macos-14 | ruff; `openconvert engines`; pytest with coverage gate 75% (`-rs` lists every skip); engine spike; JUnit + coverage XML uploaded | 1 Python lint, 2 unit tests, 3 coverage |
| `postgres` | ubuntu-24.04 + `postgres:17.2-alpine` service container | multi-worker tests against an **ephemeral** database (each test creates and drops its own schema) | 9 PostgreSQL in isolated DB |
| `web` | ubuntu-24.04 | `npm ci`, type-check + build, Vitest (JUnit), Playwright 1.49.1 (JUnit + HTML report) | 4 web build, 5 Vitest, 6 Playwright |
| `docker` | ubuntu-24.04 | wheelhouse, runtime + test images, full suite inside the image (JUnit), Compose stack on PostgreSQL with 3 workers + smoke test, worker isolation probe | 7 image build, 8 container integration, 9 (second PostgreSQL path) |
| `ffmpeg-win64` | ubuntu-24.04 | fetch + verify pinned sources, build FFmpeg, **assert the recorded SHA-256** (reproducibility), create the Corresponding Source archive | FFmpeg source distribution (WS1) |
| `desktop-windows` | windows-2022 | uses the `ffmpeg-win64` artifact; builds sidecar + Tauri shell + NSIS installer (build fails if FFmpeg ≠ its BUILDINFO); `cargo test` (navigation lock); **install → installed-app check → uninstall** stages with results uploaded | 10 Rust/Tauri build validation, 11 Windows packaging |

**Hardening:**
- **Pinned toolchains:** Python 3.12.1, Node 24.20.0 and Rust 1.100.0, the versions verified locally. pytest 8.3.4, pytest-cov 6.0.0, ruff 0.8.4, httpx 0.28.1, pypdfium2 4.30.0, PyInstaller 6.22.2. Playwright, Vitest and the other web dependencies come from `package-lock.json`; Cargo dependencies from `Cargo.lock`.
- **Pinned actions:** every action is pinned to a **commit SHA**:

  | Action | Tag | Commit |
  |---|---|---|
  | checkout | v7.0.1 | `3d3c42e5` |
  | setup-python | v7.1.0 | `6d4fd22b` |
  | setup-node | v7.1.0 | `949feb24` |
  | upload-artifact | v7.0.2 | `cf430e03` |
  | download-artifact | v8.0.2 | `9000827c` |
  | dtolnay/rust-toolchain | v1 | `683b588c` |

  These are newer majors than the v4/v5 the workflow used before. **They are untested until the first hosted run.**
- **Secrets:** none are used.
  - The Compose PostgreSQL password is generated per run and masked (`::add-mask::`).
  - The `postgres` job's password belongs to a throwaway service container and is not a secret.
  - `permissions: contents: read`.
- **Databases:** only ephemeral containers (service container or Compose volume removed with `down -v`). No job can reach a production or development database.
- **System-wide operations:** the Windows job installs the app per-user on an ephemeral runner, then uninstalls it. There are no firewall changes and no admin operations.
- **Skips are never passes:** pytest reports skips as skipped. The coverage gate is computed on what actually ran.

## 2. Local validation performed (2026-11-30)
| Check | Result |
|---|---|
| `actionlint 1.7.4` on the workflow | **PASS** (no findings) |
| `ruff check` (CI scope) | **PASS** |
| Host pytest (Windows, the `python` job's command) | see M5 final closure report §6 (final run) |
| Vitest with the CI command (`--reporter=junit --outputFile=reports/vitest.xml`) | **PASS** 14/14; JUnit file produced |
| Playwright with the CI command (`--reporter=list,junit,html`, `PLAYWRIGHT_JUNIT_OUTPUT_NAME`) | **PASS** 12/12; JUnit + HTML report produced |
| `ffmpeg-win64` job steps (fetch, build, hash, bundle) | **PASS** locally. Three independent builds gave `51184335…`; archive created and verified |
| `postgres` job equivalent (throwaway `postgres:17.2-alpine`) | M5: 6/6. Re-run in the final closure report |
| `docker` job equivalent | see final closure report |
| `desktop-windows` job equivalent (build, `cargo test`, install/check/uninstall) | see final closure report |

**Platform-specific checks that CI does not cover (manual):**
- the real Explorer install (not a service account);
- the offline test with Windows Firewall rules (needs admin);
- the interactive uninstaller's "Delete the application data" checkbox;
- the UI file dialog and download flow;
- the shutdown soak test;
- RAR with non-free `7zip-rar` (not shipped);
- Windows 7-Zip RAR, which needs 7-Zip installed.

These are recorded in `docs/release/ADDITIONAL_VERIFICATION_REPORT.md` and the evidence folder.

## 3. Getting a real hosted run (needs founder approval)
No remote exists (`git remote -v` is empty) and `gh` is not installed. Proposed steps; **nothing has been done**:
1. The founder creates a **private** GitHub repository, e.g. `openconvert-private` under their account. Name it after the trademark decision if possible.
2. In this checkout:
   ```powershell
   git remote add origin https://github.com/<account>/<private-repo>.git
   git push origin main:ci/m5-closure
   ```
   A **dedicated branch** triggers the `push` workflow without touching any default branch.
3. Watch the run under *Actions*. Record the workflow URL, run ID, job results and artifacts in this file.
4. Expected first-run risks:
   - the newer action majors;
   - `ffmpeg-win64` must reach `snapshot.debian.org` from the runner;
   - the Windows job's first-time NSIS/WiX downloads;
   - macOS Python 3.12.1 availability.

| Item | Value |
|---|---|
| Workflow URL | — (no run yet) |
| Run ID | — |
| Result | — |
