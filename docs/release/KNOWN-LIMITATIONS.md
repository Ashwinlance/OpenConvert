# Known limitations: OpenConvert 0.1.0

Everything here is known and not hidden. IDs match `PROJECT_STATUS.md`, the M5 reports and the security findings.

## All modes
- **RAR extraction depends on the 7-Zip build.** Debian/Ubuntu's DFSG 7-Zip, and therefore the default Docker image, has no RAR codecs, so OpenConvert does not offer RAR there. With a 7-Zip that has them, RAR works:
  - **official 7-Zip 26.06 for Windows**: 38/38 tests, M5 closure;
  - a Linux image with non-free `7zip-rar`: all RAR tests.

  Encrypted RAR is covered: the right password extracts the exact content, while a missing or wrong password and damaged encrypted data fail cleanly. This is tested with known-password fixtures.
- **Unix symlinks inside RAR4 archives**: official Windows 7-Zip reports them, so the archive is refused. Debian's 7-Zip does not report them, so they arrive as small plain files containing the link target. Either way, no link is ever created or followed. RAR5 symlinks and hardlinks are always rejected.
- An app or worker that is **killed mid-conversion** re-runs that conversion automatically when it starts again (restart recovery). Its old working folder is removed at the next start (desktop) or by the janitor after max(2 × task timeout, 6 h) (server).
- **KI-016: no memory cap on macOS.** The sandbox limits engine memory with Job Objects on Windows and `RLIMIT_AS` on Linux. macOS does not enforce `RLIMIT_AS`, so on macOS an engine process can use more memory than the configured `task_memory_mb`: hosted CI showed a 256 MB-limited process allocating 1.5 GB. Timeouts, CPU, file-size and core limits still apply. No OpenConvert product ships for macOS (the desktop app is Windows-only; the Docker image is Linux), so this affects only running the core or server directly on a Mac. The test is a strict expected-failure on macOS so it stays visible. A real fix would be a memory watchdog for macOS (founder or engineering decision).
- Nested archives are not extracted recursively. That is intentional.
- No HEIC, camera RAW or SVG input yet.
- Load testing beyond a 30-job burst has not been done. There is no light theme, and no screen-reader pass has been done.

## Windows desktop app
- **Unsigned installer** (provisional policy: `CODE_SIGNING_POLICY.md`). SmartScreen warns. Verify the published SHA-256 before running it. There is no auto-update (KI-013).
- **Uninstall keeps app data unless you tick "Delete the application data"** in the uninstall window. The data includes working copies of files converted in the last 24 hours, the results, the database, the log and the WebView2 profile. The silent uninstall (`/S`) always keeps it; delete `%LOCALAPPDATA%\org.openconvert.desktop` manually. Working copies expire after 24 h while the app runs (M5-SEC-03, now with a tested opt-in cleanup).
- Only light engines are bundled: Pillow, FFmpeg, pypdf, PDFium and ZIP/TAR. LibreOffice, Ghostscript, qpdf, Calibre, Tesseract/OCRmyPDF and 7-Zip are used only if installed. The Privacy & engines page shows which are missing and why (KI-011).
- The bundled FFmpeg includes encoders and decoders for formats commonly covered by patent pools (H.264, HEVC, AAC and others). Patent licensing is **not cleared** (`CODEC_PATENT_REVIEW.md`).
- Results always go to the Downloads folder. There is no "save next to the input".
- Each task starts about 1 s slower in the frozen build (worker re-entry, KI-012).
- Windows 10/11 x64 only. macOS and Linux desktop builds are not produced (KI-014).
- M5-DESK-01: in one early check run (2026-11-26), processes outlived a 15 s limit. Most likely the test counted processes it did not start; the check was fixed to count only processes from the install folder. Since then there have been 62 runs on the release candidate with no lingering process (slowest exit 3.33 s). The original cause is *probable*, not proven.
- History says "Only this browser session can see these jobs", which is web wording, shown on desktop too (cosmetic).

## Self-hosted (Docker)
- The image is 2.9 GB (KI-010). After a hard worker crash, recovery takes about 3.5 minutes with the defaults (KI-007).
- On bare-metal Linux without containers, per-task resident memory is not hard-capped (KI-008).
- The build needs the host wheelhouse step (KI-009). amd64 only.
- The image's FFmpeg is Debian's package; its source arrangement for publication is still open (`SOURCE-DISTRIBUTION.md`).

## Process
- **CI has never run on GitHub.** The repository has no remote; a push needs founder approval. The workflow is linted, and its jobs' commands were run locally (`CI_VERIFICATION_REPORT.md`).
- Legal and professional reviews are pending: codec patents, GPL distribution details, trademark, and the licence questions in `LICENSING-REVIEW.md`.
- Public contact addresses do not exist yet (placeholders in SECURITY.md, SUPPORT.md and SOURCE-OFFER.txt).
- Build environment: some networks block containers from the Debian archive. `infrastructure/ffmpeg/apt_https_relay.py` covers that case.
