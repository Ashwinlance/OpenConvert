
## Stage: install (2026-11-26 20:19:01Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| not installed beforehand | PASS | %USERPROFILE%\AppData\Local\OpenConvert |
| installer SHA-256 | info | 78f29c09f507e06dca7768cb4aff8835718183197dc8bbe389e918f696513595 |
| silent per-user install exits 0 | PASS | exit 0, 34.1s, no elevation requested |
| app installed in %LOCALAPPDATA%\OpenConvert | PASS |  |
| sidecar present | PASS |  |
| licences shipped (THIRD_PARTY_NOTICES, SOURCE-OFFER, AGPL, FFmpeg GPLv3) | PASS |  |
| licence files installed | info | 482 |
| Start-menu shortcut created | PASS |  |
| uninstall entry registered (Apps & features) | PASS |  |
| installed size | info | 146 MB |
Stage result: 0 failure(s)

## Stage: check (2026-11-26 20:19:50Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| sidecar up in 1.0s on port 54753 | PASS | (desktop_check) |
| token required | PASS | (desktop_check) |
| DNS-rebinding guard | PASS | (desktop_check) |
| desktop mode | PASS | (desktop_check) |
| UI served | PASS | (desktop_check) |
| bundled engines ['ffmpeg', 'pdfium', 'pillow', 'pypdf', 'stdlib-archive'] | PASS | (desktop_check) |
| photo.png convert -> webp completed | PASS | (desktop_check) |
| tone.wav convert -> mp3 completed | PASS | (desktop_check) |
| a.pdf merge -> pdf completed | PASS | (desktop_check) |
| per-job scratch cleaned after conversions 0 entries in scratch/ | PASS | (desktop_check) |
| no non-loopback connections from OpenConvert processes (4 processes checked) | PASS | (desktop_check) |
| close leaves no background processes [39464, 34904] | FAIL | (desktop_check) |
| crash of the app leaves no orphan sidecar [39464, 34904] | FAIL | (desktop_check) |
| desktop_check.py overall | **FAIL** | exit 1, full output in desktop_check.txt |
Stage result: 1 failure(s)

## Stage: check (2026-11-26 20:21:59Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| sidecar up in 1.0s on port 63883 | PASS | (desktop_check) |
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
| close leaves no background processes (within 15 s) all exited after 0.5s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.9s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

### Run under active outbound-block firewall rules for openconvert.exe and openconvert-sidecar.exe

## Stage: check (2026-11-26 20:27:13Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| sidecar up in 2.0s on port 59865 | PASS | (desktop_check) |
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
| close leaves no background processes (within 15 s) all exited after 0.7s | PASS | (desktop_check) |
| crash of the app leaves no orphan sidecar (within 15 s) all exited after 0.8s | PASS | (desktop_check) |
| desktop_check.py overall | PASS | exit 0, full output in desktop_check.txt |
Stage result: 0 failure(s)

## Stage: uninstall (2026-11-26 20:28:06Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| silent uninstall exits 0 | PASS | exit 0 |
| install folder removed | PASS |  |
| Start-menu shortcut removed | PASS |  |
| uninstall entry removed | PASS |  |
| no OpenConvert processes left | PASS |  |
| app data left after uninstall | info | 283 files (24 user uploads/outputs) in %LOCALAPPDATA%\org.openconvert.desktop |
Stage result: 0 failure(s)

## Stage: install (2026-11-26 20:29:03Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| not installed beforehand | PASS | %USERPROFILE%\AppData\Local\OpenConvert |
| installer SHA-256 | info | 78f29c09f507e06dca7768cb4aff8835718183197dc8bbe389e918f696513595 |
| silent per-user install exits 0 | PASS | exit 0, 11.7s, no elevation requested |
| app installed in %LOCALAPPDATA%\OpenConvert | PASS |  |
| sidecar present | PASS |  |
| licences shipped (THIRD_PARTY_NOTICES, SOURCE-OFFER, AGPL, FFmpeg GPLv3) | PASS |  |
| licence files installed | info | 482 |
| Start-menu shortcut created | PASS |  |
| uninstall entry registered (Apps & features) | PASS |  |
| installed size | info | 146 MB |
Stage result: 0 failure(s)

### First-launch reproduction (app data folder deleted beforehand)

## Stage: check (2026-11-26 20:29:55Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| sidecar up in 3.8s on port 54185 | PASS | (desktop_check) |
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

### Final uninstall

## Stage: uninstall (2026-11-26 20:30:37Z, Microsoft Windows 11 Home Single Language, PS 5.1.26100.10068, user context: 12)-char user
| Check | Result | Detail |
|---|---|---|
| silent uninstall exits 0 | PASS | exit 0 |
| install folder removed | PASS |  |
| Start-menu shortcut removed | PASS |  |
| uninstall entry removed | PASS |  |
| no OpenConvert processes left | PASS |  |
| app data left after uninstall | info | 213 files (7 user uploads/outputs) in %LOCALAPPDATA%\org.openconvert.desktop |
Stage result: 0 failure(s)
