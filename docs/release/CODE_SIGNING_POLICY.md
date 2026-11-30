# Windows code signing: options and provisional policy

**Status: founder decision required.** Nothing has been purchased, no certificate or signing account has been created, and no key exists. Researched 2026-11-30. Prices and eligibility change, so confirm them with the provider before deciding.

## 1. Options compared

| | A1. Azure Artifact Signing (formerly Trusted Signing) | A2. OV certificate from a public CA | A3. SignPath Foundation (free for OSS) | A4. Certum "Open Source Code Signing" | B. Unsigned, with published checksums |
|---|---|---|---|---|---|
| Cost | About US$9.99/month (Basic) [1] | About US$150–300/year [1] | Free [3] | From €69 for the certificate alone; €359 with card and reader (Certum shop, Nov 2026) [4] | Free |
| Who can get it | Organisations in the USA, Canada, EU and UK. **Individuals: USA and Canada only** [1] | Worldwide; identity validation by the CA [1] | OSI-licensed projects with **no proprietary components**, already **released**, actively maintained, MFA for all members, automated verifiable builds; the certificate is issued to SignPath Foundation, which appears as the **publisher** [3] | Open-source developers; identity validation; key on Certum's card or SimplySign cloud HSM [4] | — |
| Publisher name shown by Windows | Founder's verified organisation or name | Founder's organisation | "SignPath Foundation" | Certum OSS certificate subject (developer's name) | "Unknown publisher" |
| Key storage | Microsoft-managed (no token) [1] | HSM or hardware token required since June 2023 [1] | SignPath-managed | Card or cloud HSM | none |
| SmartScreen | Warnings until reputation builds [1][2] | Same as Artifact Signing [1][2] | Same: reputation builds over time | Same | Strong warning; enterprises may block it [1] |
| CI integration | GitHub Actions / signtool integration, no token [1] | Token or cloud-HSM tooling per CA | SignPath GitHub integration; every release needs manual approval [3] | SimplySign desktop or cloud tools | none needed |
| Renewal | Monthly subscription | Yearly; validity at most 459 days since 2026-02-27 [4] | Per program terms | Yearly | — |

EV certificates no longer bypass SmartScreen. Since 2024 they build reputation the same way OV certificates do, so the EV premium buys nothing for SmartScreen [1][2]. A self-signed certificate gives **no** public trust: Windows blocks installation for public users [1]. It is not an option for distribution.

### Points that matter specifically for OpenConvert
- **India is the first intended market.** If the signing identity is an individual outside the USA and Canada, or an organisation outside the USA, Canada, EU and UK, Azure Artifact Signing is **not available** [1]. The founder should confirm which identity will sign and where it is registered.
- **SignPath Foundation**:
  - It requires the project to be **already released**, so it cannot sign the first release.
  - It requires "no proprietary component". The installer contains Microsoft's WebView2 loader (BSD-style licence) and the Microsoft Visual C++ runtime that the Rust shell links. Whether these count as allowed "System Libraries" is for SignPath to decide.
  - The certificate is issued to SignPath Foundation, so Windows shows *SignPath Foundation*, not OpenConvert, as the publisher [3].
- With **every** option, SmartScreen will still warn on the first downloads of each new build until reputation accumulates [2]. Signing does not remove the warning on day one. It does establish who published the file and protects it from tampering after signing.

## 2. Recommendation (for the founder to decide)
1. **First public release: B, intentionally unsigned**, under the provisional policy below. Apply to SignPath Foundation immediately after that release, or to Certum OSS if a personal publisher name is preferred.
2. Switch to **A1 (Azure Artifact Signing)** if the project becomes an eligible organisation, or to **A2/A4** if the founder wants the publisher shown as OpenConvert or as their own name from the start and accepts the cost.

## 3. Provisional policy while unsigned (applies now)
- The installer is **labelled unsigned** everywhere it is offered. Nothing claims or implies a signature.
- The official SHA-256 is published next to the download (`SHA256SUMS.txt`) and in the release notes. The install guide shows how to verify it:
  ```powershell
  Get-FileHash .\OpenConvert_0.1.0_x64-setup.exe -Algorithm SHA256
  ```
- The install guide describes the SmartScreen dialog honestly: "Windows protected your PC" → *More info* → *Run anyway*. It explains why the dialog appears, and to run anyway **only** if the checksum matches.
- Being unsigned is listed in `KNOWN-LIMITATIONS.md` as a release limitation.
- The binary is reproducible from tagged source. The FFmpeg build is byte-for-byte reproducible today; full reproducibility of the installer is not yet demonstrated.

## 4. If a trusted certificate is chosen later: integration requirements
- Sign `openconvert.exe`, the sidecar executables and the NSIS installer. Tauri's `bundle.windows.signCommand` (or `certificateThumbprint`) runs signing during bundling.
- Never store the key or the credentials in the repository or in plain CI variables. Use the provider's managed key: Artifact Signing, a cloud HSM, or SignPath's agent. Secrets go in GitHub encrypted secrets, scoped to a protected `release` environment that requires a reviewer.
- After building, verify with `signtool verify /pa /all /v <file>` and `Get-AuthenticodeSignature`:
  - the signature is valid;
  - the chain leads to a Microsoft Trusted Root Program CA;
  - a timestamp countersignature is present.
- Verify again **after** the installer is packaged, and once more on a clean machine after installation.
- Microsoft's guidance: release certificates and signing credentials must not be created, exported or committed by an automated agent [1]. The founder (or a designated maintainer) performs enrolment.

## 5. Questions for the founder
1. Individual or organisation, and in which country? This decides whether A1 is possible at all.
2. Budget for signing: none (B, then SignPath), about €70–€360 once plus yearly (Certum OSS), or about US$120–300/year (A1/A2)?
3. Is "SignPath Foundation" acceptable as the publisher name shown by Windows?

## Sources
1. Microsoft Learn, *Code signing options for Windows app developers*, updated 2026-11-11: https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options
2. Microsoft Learn, *SmartScreen reputation for Windows app developers*: https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation
3. SignPath Foundation, *Conditions for Open Source projects*: https://signpath.org/terms
4. Certum shop, *Open Source Code Signing* products and 2026 validity notice: https://shop.certum.eu/open-source-code-signing-code.html, https://shop.certum.eu/open-source-code-signing.html
