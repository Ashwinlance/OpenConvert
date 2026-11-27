# M5 evidence (Windows desktop, real installation)

Raw outputs from the M5 normal-installation, offline and uninstall tests, copied unchanged
(only the encoding was normalised to UTF-8) from the test working folder.

| File | What it is |
|---|---|
| `normal-install-results.md` | Every stage run by `tests/desktop/normal_install_check.ps1`, launched through Windows Explorer (outside the Claude app's MSIX virtualisation), in order: install, check (run 1: **2 FAIL**), check (run 2), check under firewall block, uninstall, reinstall, check after deleting app data (first-launch reproduction), final uninstall. |
| `desktop-check-first-launch-repro.txt` | Full `tests/desktop/desktop_check.py` output of the last check run. Earlier runs' full output was overwritten by the next run; their PASS/FAIL lines are in `normal-install-results.md`. |
| `firewall-offline-test.log` | Log of `tests/desktop/firewall_offline_test.ps1` (elevated): the two outbound-block rules added, the test signal, and verified removal (0 rules left). |

| `retest-fixed-installer-results.md` | Re-test on 2026-11-27 of the rebuilt installer `0c555869…` (with M5-SEC-01): install, check ×2, manual window check, uninstall. All PASS. |
| `retest-desktop-check-run2.txt` | Full `desktop_check.py` output of the re-test's second check run. |

Stage timestamps carry a `Z` suffix but are local time (IST), because of the script's `{0:u}` format.
The "user context" column header shows `12)-char user` because of a formatting bug in the
script at the time (fixed afterwards); it only records the length of the account name.
The first set tested the pre-fix installer, SHA-256 `78f29c09f507e06dca7768cb4aff8835718183197dc8bbe389e918f696513595`
(kept in `dist/desktop/m5-prefix/`). The re-test used `0c555869ed2c10d35eb1f05c8c20932cfc676f1fb63279261b3a06a32827bce0`.
