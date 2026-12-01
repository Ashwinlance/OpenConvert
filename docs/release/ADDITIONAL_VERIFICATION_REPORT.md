# Additional verification (M5 closure, Workstream 8)

All tests ran on Windows 11 x64 between 2026-11-30 and 2026-12-01. Installed-app tests were launched through Explorer, as normal user processes, against the release candidate (RC):
- installer `7f4d04710fd36c8ace268defef27c3627493e0d72e22153d9ae4674669bff020`;
- built from commit `b2841ab`.

Raw outputs are in `docs/release/evidence/closure/`.

## A. Intermittent slow shutdown (M5-DESK-01)

### Original failure (kept on record)
Check run 1 of the M5 normal installation (2026-11-26) failed two checks:
- "close leaves no background processes";
- "crash leaves no orphan sidecar".

The same two PIDs (39464, 34904) were still present 15 s after each check. Evidence: `docs/release/evidence/normal-install-results.md`.

### Investigation
| Finding | Source |
|---|---|
| The harness identified "our" processes **by name**: `openconvert*`, `openconvert-sidecar*`, **`ffmpeg*`** | `tests/desktop/desktop_check.py` at the time (transcript: the pattern was introduced before run 1) |
| The audit in run 1 counted **4** processes; every passing run counts 2 | run 1 output: "(4 processes checked)" |
| The **same** two PIDs survived the close check **and** the crash check, more than 20 s apart. Between those checks the test's first instance had been **force-killed** (`taskkill /F`), and its second instance and that instance's sidecar left nothing behind | run 1 output |
| A few minutes later, a search for `openconvert.exe` / `openconvert-sidecar.exe` found **no** process | session record |
| No auto-launch by the installer (0 processes at 0, 3 and 8 s after install); a first-launch reproduction passed | M5 report |

### Root cause
**Probable, not proven:** a test-harness false positive. Two processes the test never started were counted as OpenConvert's, either a second app instance or another program's `ffmpeg.exe`. Nobody recorded their names at the time, so this can't be confirmed retroactively.

### Fix (commit `6103526`)
- Processes now count as OpenConvert's only if their **executable lives inside the installed app folder**.
- The test refuses to start if OpenConvert is already running. That is reported as a failed precondition, not a product failure.

### Lifecycle review (code)
| Event | What happens |
|---|---|
| Window closed | The Tauri `RunEvent::Exit` handler kills the sidecar and waits for it |
| Shell killed | The sidecar's parent-watch thread waits on the parent process handle and exits |
| Workers and FFmpeg | They run inside Job Objects with kill-on-close, so they die when the sidecar's handles close |

### Repeated tests on the RC
| Test | Result |
|---|---|
| Installed-app check (13 internal checks), run 1 | **PASS**: close 0.6 s, crash 0.7 s |
| Installed-app check, run 2 | **PASS**: close 0.6 s, crash 0.9 s |
| Soak run 1 (30 cycles: 10 close, 10 kill, 10 kill-busy) | Processes: **30/30 PASS**, slowest exit 1.79 s. Scratch check: **2 FAIL**. Cause: my criterion counted *any* scratch entry at the next start, including the new scratch of a job that the app's restart recovery was re-running (3 processes instead of 2 at those starts). Output: `rc-shutdown-soak-run1-criterion-defect.txt` |
| Soak run 2, corrected criterion (the **killed** job's scratch folders must be gone) | **30/30 PASS**. Slowest exit 3.33 s (median 0.70–0.80 s). Every killed job's scratch folder was removed at the next start. Output: `rc-shutdown-soak-run2.txt` |

**Status: RESOLVED for the reproducible behaviour.** No lingering process in 62 RC runs: 2 checks and 60 soak cycles. The original event's root cause remains *probable*, so this stays listed in `KNOWN-LIMITATIONS.md` until CI repeats the check on clean runners.

### Temporary files after a crash: defect found and fixed
A process killed mid-conversion leaves its per-job scratch folder behind; the runner's `finally` cannot run. That folder holds working copies of user files, and they stayed forever. Fixed in commit `942e94b`:
- desktop startup clears `scratch/`;
- the janitor removes scratch entries older than max(2 × task timeout, 6 h).

Covered by unit tests and verified by soak run 2.

## B. Encrypted RAR with a known password
Fixtures: five archives from the **rarfile** test suite (ISC; commit `d2f7df6`). The password `password` is documented in rarfile's `test/test_api.py`. Provenance and hashes are in `tests/fixtures/rar/encrypted/PROVENANCE.md`.

| Case | Expectation | Linux 7-Zip 25.00 + `7zip-rar` | Windows 7-Zip 26.06 |
|---|---|---|---|
| Correct password: RAR5 data / RAR5 header / RAR5 BLAKE2 / RAR3 data / RAR3 header | Completes; decrypted content SHA-256 equals 7-Zip's own extraction | see the final closure report §6 | **5/5 PASS** |
| Missing password | `password_required`, no output | as above | **5/5 PASS** |
| Wrong password | `wrong_password`, no output, password never in the job summary | as above | **5/5 PASS** |
| Corrupted encrypted data, correct password | Fails cleanly, no output (`wrong_password` or `input_corrupt`: RAR cannot tell damage from a wrong key) | as above | **2/2 PASS** |

**RAR3 data with non-empty content.** rarfile's RAR3 fixtures contain only empty files. So a one-off run used the SharpCompress test archives (MIT, commit `bbc27e1`; password `test` from its tests): RAR4 and RAR5, data-only and header encryption. Each was run with the correct, missing and wrong password: **12/12 correct**. Decrypted `jpg`, `exe` and `txt` members matched 7-Zip's own output. These fixtures are **not committed** because they contain a Windows `.exe`. Output: `windows-7zip-sharpcompress-encrypted-rar.txt`.

## C. Windows 7-Zip
| Item | Value |
|---|---|
| Version | 7-Zip **26.06** x64 (2026-11-06), the latest official release |
| Source | `https://www.7-zip.org/a/7z2606-x64.exe`, SHA-256 `9b697f65…`. Byte-identical to the official SourceForge copy. The installer is not Authenticode-signed (7-Zip's official installers are unsigned) |
| How it was used | Unpacked in an offline container, **not installed** (no system change), and selected with `OPENCONVERT_7Z` |
| RAR codecs | Rar1, Rar2, Rar3, Rar5 decoders present |
| RAR suite (`tests/engines/test_rar_archives.py`) | **38/38 PASS**, run separately from the Linux evaluation |
| Full host suite with this 7-Zip and the self-built FFmpeg | **247 passed, 0 failed, 22 skipped** (final run) |

**Finding: different symlink reporting.** libarchive's Unicode fixture contains a Unix symlink.
- Windows 7-Zip 26.06 reports its mode (`lrwxr-xr-x`), so OpenConvert **rejects** the archive (fail-closed).
- Debian 7-Zip 25.00 reports no attributes, so the member arrives as a 54-byte plain file.

Both are safe, and a real link never reaches disk. The test now accepts exactly these two outcomes; it had previously encoded only the Linux behaviour.

**Finding: test-helper defect.** The `sevenzip` fixture in `test_m3_engines.py` replaced the engine's 7-Zip path with `shutil.which("7z")`. With 7-Zip outside PATH, two tests failed (`test_extract_7z`, `test_encrypted_7z_and_zip`, FileNotFoundError). Fixed to use the engine's lookup (`d7f3ff5`). After the fix, both pass on Windows.

## D. Uninstallation and residual data
| Item | Finding |
|---|---|
| Silent uninstall (`uninstall.exe /S`) | Removes the app, shortcut and uninstall key. **Keeps** `%LOCALAPPDATA%\org.openconvert.desktop` (database, log, WebView2 profile, working copies of user files from the last 24 h). There is no silent switch to delete it |
| Interactive uninstall | Shows **"Delete the application data"**, **unchecked by default**. Ticked, it removes `%APPDATA%\org.openconvert.desktop` and `%LOCALAPPDATA%\org.openconvert.desktop`. **Verified on the RC:** before, 494 files (34 user uploads/outputs); after, everything removed, no processes, the user's Downloads untouched |
| Retention while installed | Working copies expire after 24 h, removed by the janitor while the app runs. Crash leftovers are now cleared at the next start (A) |
| Assessment | Keeping data by default on uninstall is the conservative choice: it never deletes silently, and some users reinstall or upgrade. But the data includes **copies of user files**. The opt-in cleanup exists and works, and the documentation now explains it |
| Possible future improvements (founder decision, not implemented: no new features in M5) | (1) a shorter desktop retention, e.g. 1 h; (2) delete uploads as soon as a job finishes; (3) a "Clear my OpenConvert data" button on the Privacy page |

The user-facing explanation is in `docs/deployment/desktop.md` ("Uninstall") and `KNOWN-LIMITATIONS.md`.
