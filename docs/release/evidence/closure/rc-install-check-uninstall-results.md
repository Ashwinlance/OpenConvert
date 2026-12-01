# M5 final closure: release candidate (commit b2841ab), installer sha256 7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020

## Stage: install (2026-12-01 06:56:40Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| not installed beforehand | PASS | %USERPROFILE%\AppData\Local\OpenConvert |
| installer SHA-256 | info | 7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020 |
| silent per-user install exits 0 | PASS | exit 0, 42.4s, no elevation requested |
| app installed in %LOCALAPPDATA%\OpenConvert | PASS |  |
| sidecar present | PASS |  |
| licences shipped (THIRD_PARTY_NOTICES, SOURCE-OFFER, AGPL, FFmpeg GPLv3) | **FAIL** |  |
| licence files installed | info | 517 |
| Start-menu shortcut created | PASS |  |
| uninstall entry registered (Apps & features) | PASS |  |
| installed size | info | 107 MB |
Stage result: 1 failure(s)

> Run 1 above: the licence check FAILED because the test still expected the old FFmpeg GPLv3 file; the RC ships FFmpeg under GPLv2 (files verified present). Test updated; uninstall + clean reinstall below.

## Stage: uninstall (2026-12-01 06:58:00Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| silent uninstall exits 0 | PASS | exit 0 |
| install folder removed | PASS |  |
| Start-menu shortcut removed | PASS |  |
| uninstall entry removed | PASS |  |
| no OpenConvert processes left | PASS |  |

## Stage: install (2026-12-01 07:01:07Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| not installed beforehand | PASS | %USERPROFILE%\AppData\Local\OpenConvert |
| installer SHA-256 | info | 7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020 |
| silent per-user install exits 0 | PASS | exit 0, 8.4s, no elevation requested |
| app installed in %LOCALAPPDATA%\OpenConvert | PASS |  |
| sidecar present | PASS |  |
| licences shipped (notices, source offer, AGPL, FFmpeg GPLv2 + BUILDINFO, WebView2 SDK, crate texts) | PASS |  |
| installed FFmpeg matches its BUILDINFO | PASS | 51184335c6987c899a4b69491d9d01a90d13358e00e18cb916ffbfcc16f03ab2 |
| licence files installed | info | 517 |
| Start-menu shortcut created | PASS |  |
| uninstall entry registered (Apps & features) | PASS |  |
| installed size | info | 107 MB |
Stage result: 0 failure(s)
| app data left after uninstall | info | 0 files (0 user uploads/outputs) in %LOCALAPPDATA%\org.openconvert.desktop |
Stage result: 0 failure(s)

### Check run 1

## Stage: check (2026-12-01 07:04:44Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| sidecar up in 1.1s on port 55218 | PASS | (desktop_check) |
| token required | PASS | (desktop_check) |
| DNS-rebinding guard | PASS | (desktop_check) |
| desktop mode | PASS | (desktop_check) |
| UI served | PASS | (desktop_check) |
| bundled engines ['ffmpeg', 'pdfium', 'pillow', 'pypdf', 'stdlib-archive'] | PASS | (desktop_check) |
| photo.png convert -> webp completed | PASS | (desktop_check) |
| tone.wav convert -> mp3 completed | PASS | (desktop_check) |
| a.pdf merge -> pdf completed | PASS | (desktop_check) |
| per-job scratch cleaned after conversions 0 entries in scratch/ | PASS | (desktop_check) |
| no non-loopback connections from OpenConvert processes (2 processes checked) | PASS | (desktop_check) |
| close leaves no background processes (within 15 s) all exited after 0.6s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.7s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

### Check run 2

## Stage: check (2026-12-01 07:06:02Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| sidecar up in 1.0s on port 58671 | PASS | (desktop_check) |
| token required | PASS | (desktop_check) |
| DNS-rebinding guard | PASS | (desktop_check) |
| desktop mode | PASS | (desktop_check) |
| UI served | PASS | (desktop_check) |
| bundled engines ['ffmpeg', 'pdfium', 'pillow', 'pypdf', 'stdlib-archive'] | PASS | (desktop_check) |
| photo.png convert -> webp completed | PASS | (desktop_check) |
| tone.wav convert -> mp3 completed | PASS | (desktop_check) |
| a.pdf merge -> pdf completed | PASS | (desktop_check) |
| per-job scratch cleaned after conversions 0 entries in scratch/ | PASS | (desktop_check) |
| no non-loopback connections from OpenConvert processes (2 processes checked) | PASS | (desktop_check) |
| close leaves no background processes (within 15 s) all exited after 0.6s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.9s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

### Manual checks on the installed release candidate (2026-12-01)
| Check | Result | Detail |
|---|---|---|
| window shows the UI from the local server (navigation lock allows it) | PASS | Convert page rendered |
| Privacy & engines page | PASS | ffmpeg 7.1.5-openconvert Available; missing optional engines shown in red with reasons |
| normal close (WM_CLOSE, as the window's X) leaves no processes | PASS | 0 OpenConvert processes at the first check (<1 s). The X-button click itself did not land: the desktop shell had focus |
| interactive uninstall: "Delete the application data" shown, unchecked by default | PASS | screenshot |
| interactive uninstall with the box ticked | PASS | "Uninstallation Complete"; install folder, Start-menu shortcut, uninstall key, %LOCALAPPDATA% and %APPDATA% org.openconvert.desktop (494 files before, 34 user uploads/outputs) all removed; no processes left; Downloads untouched |
