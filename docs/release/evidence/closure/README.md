# M5 final closure evidence (2026-11-30 to 2026-12-01)

Raw outputs. Only the encoding was normalised (UTF-8, LF). Interpretation: `../../M5-FINAL-CLOSURE-REPORT.md` §6.

| File | Content |
|---|---|
| `rc-install-check-uninstall-results.md` | Release candidate `7f4d0471…`, in order: install run 1 (1 FAIL: outdated test expectation), silent uninstall, clean reinstall (10/10), check runs 1 and 2, manual checks incl. interactive uninstall with "Delete the application data" |
| `rc-desktop_check-run1.txt`, `rc-desktop_check-run2.txt` | Full output of the installed-app checks |
| `rc-shutdown-soak-run1-criterion-defect.txt` | First 30-cycle soak; 2 scratch FAILs caused by the test criterion (see report §3) |
| `rc-shutdown-soak-run2.txt` | Second soak with the corrected criterion: 30/30 |
| `rc-cargo-test.txt` | Navigation-lock unit tests on the RC sources |
| `docker-container-rar-postgres.txt` | Container suite, RAR evaluation image (non-free 7zip-rar), PostgreSQL |
| `windows-7zip-sharpcompress-encrypted-rar.txt` | One-off encrypted RAR4/RAR5 run with official Windows 7-Zip 26.06 |
| `ffmpeg-BUILDINFO.txt` | Build record of the bundled FFmpeg |
| `ffmpeg-reproducibility-normalisation.txt` | Five builds, raw vs normalised hashes, PE checksum cross-check, final source archive hash |
