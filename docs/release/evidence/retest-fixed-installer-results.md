# M5 re-test: installer rebuilt with the M5-SEC-01 fix (commit 07847eb)

## Stage: install (2026-11-27 14:38:22Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| not installed beforehand | PASS | %USERPROFILE%\AppData\Local\OpenConvert |
| installer SHA-256 | info | 0c555869ed2c10d35eb1f05c8c20932cfc676f1fb63279261b3a06a32827bce0 |
| silent per-user install exits 0 | PASS | exit 0, 23.8s, no elevation requested |
| app installed in %LOCALAPPDATA%\OpenConvert | PASS |  |
| sidecar present | PASS |  |
| licences shipped (THIRD_PARTY_NOTICES, SOURCE-OFFER, AGPL, FFmpeg GPLv3) | PASS |  |
| licence files installed | info | 482 |
| Start-menu shortcut created | PASS |  |
| uninstall entry registered (Apps & features) | PASS |  |
| installed size | info | 146 MB |
Stage result: 0 failure(s)

### Check run 1

## Stage: check (2026-11-27 14:38:58Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| sidecar up in 0.5s on port 65272 | PASS | (desktop_check) |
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
| close leaves no background processes (within 15 s) all exited after 0.3s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.4s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

### Check run 2

## Stage: check (2026-11-27 14:39:48Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| sidecar up in 1.0s on port 52849 | PASS | (desktop_check) |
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
| close leaves no background processes (within 15 s) all exited after 0.4s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.6s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

### Manual check of the window (navigation lock), started normally through Explorer
| Check | Result | Detail |
|---|---|---|
| window leaves the loading page and shows the UI from the local server | PASS | screenshot: Convert page rendered |
| in-app navigation (Privacy & engines, History) | PASS | missing engines listed with reasons |
| result download from History (photo.webp) | PASS | saved to Downloads, 630 bytes, RIFF/WEBP, no prompt |
| closing with the window's X button leaves no processes | PASS | 0 OpenConvert processes at the first check (<1 s) |

## Stage: uninstall (2026-11-27 14:41:06Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12-char user)
| Check | Result | Detail |
|---|---|---|
| silent uninstall exits 0 | PASS | exit 0 |
| install folder removed | PASS |  |
| Start-menu shortcut removed | PASS |  |
| uninstall entry removed | PASS |  |
| no OpenConvert processes left | PASS |  |
| app data left after uninstall | info | 234 files (14 user uploads/outputs) in %LOCALAPPDATA%\org.openconvert.desktop |
Stage result: 0 failure(s)
