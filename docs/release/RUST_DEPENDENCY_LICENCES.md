# Rust dependency licences (Tauri desktop shell)

**Status: RESOLVED (engineering).** Every one of the 245 crates in the Windows build graph now ships licence text in the installer. Legal review of licence *sufficiency* is listed in section 4. This document does not claim compliance.

## 1. The five crates that were missing licence texts
Versions are from `apps/desktop/src-tauri/Cargo.lock`. Each `.crate` file's SHA-256 was confirmed equal to the lockfile `checksum`. None of the five published packages contains a licence file. The text was taken from the **upstream repository at the exact git commit** recorded in each crate's `.cargo_vcs_info.json`, i.e. the commit the package was published from.

| Crate | Version | SPDX (Cargo.toml) | Published from | Licence text source | Text SHA-256 |
|---|---|---|---|---|---|
| alloc-stdlib | 0.3.0 | BSD-3-Clause | dropbox/rust-alloc-no-stdlib `0a81fd6`, path `alloc-stdlib` | `LICENSE` at that commit ("Copyright (c) 2016 Dropbox, Inc.") | `c0c56f26…` |
| selectors | 0.38.0 | MPL-2.0 | servo/stylo `572ecba`, path `selectors` | The repository has **no** LICENSE file at that commit. Every source file carries the MPL-2.0 header pointing to mozilla.org/MPL/2.0, so the **canonical MPL-2.0 text** from mozilla.org is used | `3f3d9e00…` |
| webview2-com | 0.39.1 | MIT | wravery/webview2-rs `edc2caf`, path `crates/webview2-com` | `LICENSE` at that commit ("Copyright (c) 2021 Bill Avery") | `0dcf4151…` |
| webview2-com-macros | 0.8.1 | MIT | wravery/webview2-rs `dffa41a`, path `crates/callback-macros` | `LICENSE` at that commit (identical text) | `0dcf4151…` |
| webview2-com-sys | 0.39.1 | MIT | wravery/webview2-rs `edc2caf`, path `crates/bindings` | `LICENSE` at that commit | `0dcf4151…` |

The texts and their provenance (`SOURCE.txt`: URL, commit, SHA-256, retrieval date) live in `infrastructure/licenses/texts/crates/<crate>-<version>/`. The collector ships them **only** for those exact versions, so a version bump finds no text and is flagged for review. The inventory column "Licence text origin" marks them as upstream texts.

### 1.1 Newly identified: Microsoft WebView2 SDK loader (statically linked)
`webview2-com-sys` 0.39.1 contains Microsoft's `WebView2LoaderStatic.lib`. On the `x86_64-pc-windows-msvc` target it is **statically linked into `openconvert.exe`**: `#[link(name = "WebView2LoaderStatic", kind = "static")]`.

| Item | Value |
|---|---|
| Component | Microsoft Edge WebView2 SDK loader |
| Version | **1.0.3800.47**, from the version resource of the `WebView2Loader.dll` shipped beside the static library. That DLL carries a valid Microsoft Authenticode signature |
| Provenance | The crate's `x64/WebView2LoaderStatic.lib` and `x64/WebView2Loader.dll` are **byte-identical** to `build/native/x64/` in the NuGet package `Microsoft.Web.WebView2` 1.0.3800.47 |
| Licence | BSD-3-Clause-style Microsoft licence (`LICENSE.txt`), plus `NOTICE.txt` (third-party notices, with an offer to obtain related open-source code from Microsoft) |
| Shipped | `licenses/microsoft/webview2-sdk-1.0.3800.47/` (LICENSE.txt, NOTICE.txt, SOURCE.txt) |

## 2. All 245 crates
| | Count |
|---|---|
| Crates in the build graph (`cargo metadata --filter-platform x86_64-pc-windows-msvc`) | 245 |
| Licence files taken from the crate package itself | 240 |
| Licence files supplied from upstream (section 1) | 5 |
| Crates with **no** licence file | **0** (was 5) |
| Dual- or multi-licensed crates | 173 |
| … with a separately named file for every alternative | 167 |
| … with one combined file containing every alternative | 2 (cargo_toml 1.0.1, chrono 0.4.45: MIT and Apache texts in one file) |
| … whose package carries only one alternative's text | 3 (see below) |

**No licence alternative was selected by OpenConvert.** Every licence file a crate package contains is shipped. The three packages that carry only one alternative's text are:
- brotli-decompressor 6.4.0 (`BSD-3-Clause/MIT`): BSD-3-Clause text;
- ident_case 1.0.1 (`MIT/Apache-2.0`): MIT text;
- dunce 1.0.5 (`CC0-1.0 OR MIT-0 OR Apache-2.0`): CC0 text.

These are shipped as their authors published them.

The count is **over-inclusive**. It contains build-time-only crates (build scripts, proc-macros such as `tauri-build` and `cargo_toml`) that are not linked into the shipped binary. Shipping their licences is harmless.

## 3. Installer verification (release candidate)
The release-candidate installer was unpacked with 7-Zip 26.06, without installing. The checks were:
- `licenses/rust/` holds a folder for each of the 245 crates;
- the five crates above each contain their licence text **and** `SOURCE.txt`;
- the folder names carry the exact versions, so nothing comes from a different version;
- `licenses/microsoft/webview2-sdk-1.0.3800.47/` is present.

**Defect found and fixed during this check.** In the first RC build (`d264a493…`, kept in `dist/desktop/rc0-superseded/`), `webview2-com-macros-0.8.1/SOURCE.txt` was missing. In this deep checkout its full path exceeds Windows' 260-character limit; Python reported the file as absent, and the collector skipped it **without an error**.

The collector now uses extended-length paths and stops the build if any supplied licence file is not copied (commit `b2841ab`). Results for the final RC are in `M5-FINAL-CLOSURE-REPORT.md` §6.

## 4. For legal review ⚖
1. Is the canonical MPL-2.0 text sufficient for `selectors` 0.38.0, whose repository at the published commit has no LICENSE file but whose source headers reference MPL-2.0? MPL-2.0 §3.2 also requires informing recipients where the Source Code Form is available: crates.io, exact version in the inventory.
2. Shipping one alternative's text for the three packages above.
3. The WebView2 SDK loader licence and NOTICE: any further attribution needed in the app or its documentation?
