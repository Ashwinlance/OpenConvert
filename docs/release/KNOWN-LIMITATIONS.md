# Known limitations: OpenConvert 0.1.0

Everything here is known and not hidden. IDs match `PROJECT_STATUS.md`, the M5 report and the security findings.

## All modes
- **RAR extraction is not available in the default Docker image or with Debian/Ubuntu's DFSG 7-Zip.** Those 7-Zip builds have no RAR codecs, so OpenConvert does not offer RAR. With a 7-Zip that has the codecs, RAR and RAR5 extraction works: 26/26 tests with real libarchive fixtures in a Linux image with non-free `7zip-rar`. Upstream 7-Zip for Windows includes the codec but was **not tested** (7-Zip is not installed on the test PC). Encrypted RAR asks for a password, and a wrong password is reported as such. Successful extraction of an encrypted RAR with the right password has not been tested.
- **RAR4 symbolic links are extracted as small plain files** containing the link target, because `7z l` does not flag them. They are never followed. RAR5 symlinks and hardlinks are rejected.
- Nested archives are not extracted recursively. That is intentional.
- No HEIC, camera RAW or SVG input yet. There is no format-breadth milestone.
- Load testing beyond a 30-job burst has not been done. There is no light theme, and no screen-reader pass has been done.

## Windows desktop app
- **Unsigned installer.** SmartScreen asks for confirmation. There is no auto-update (KI-013).
- **Uninstall keeps app data.** `%LOCALAPPDATA%\org.openconvert.desktop` stays behind, including the conversion copies of uploaded files and results from the last 24 hours. It also holds the WebView2 profile, the database and the log. Working copies are cleared only while the app runs (24-hour retention). To remove everything, delete that folder after uninstalling (M5-SEC-03).
- Only light engines are bundled: Pillow, FFmpeg, pypdf, PDFium and ZIP/TAR. LibreOffice, Ghostscript, qpdf, Calibre, Tesseract/OCRmyPDF and 7-Zip are used only if installed. The Privacy & engines page shows which are missing and why (KI-011).
- Results always go to the Downloads folder. There is no "save next to the input".
- Each task starts about 1 s slower in the frozen build (worker re-entry, KI-012).
- Windows 10/11 x64 only. macOS and Linux desktop builds are not produced (KI-014).
- In one of six installed-app check runs (none on the final build), app processes took longer than 15 s to exit after closing (M5-DESK-01). The cause is not found.
- History says "Only this browser session can see these jobs", which is web wording, shown on desktop too (cosmetic).

## Self-hosted (Docker)
- The image is 2.9 GB (KI-010). After a hard worker crash, recovery takes about 3.5 minutes with the defaults (KI-007).
- On bare-metal Linux without containers, per-task resident memory is not hard-capped (KI-008).
- The build needs the host wheelhouse step (KI-009). amd64 only.

## Process
- **CI has never run.** The repository has not been pushed. The workflow is linted (actionlint), and every job's commands were run locally. See the M5 report.
- Legal review is pending: FFmpeg source obligations, codec patents and trademark. See `LICENSING-REVIEW.md`.
