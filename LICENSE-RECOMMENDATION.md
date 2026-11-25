# Licence Recommendation

**Recommendation: GNU AGPL-3.0-or-later** for all OpenConvert source code, contributions under the **Developer Certificate of Origin (DCO)**. Brand assets (name, logo) excluded from the code licence and covered by a separate trademark policy.

Status: **approved by the founder on 2026-11-25.** `LICENSE` contains the official AGPL-3.0 text from gnu.org.

## Why AGPL-3.0-or-later

1. **Mission fit.** OpenConvert promises every feature to every user. Under permissive licences, anyone could host a modified OpenConvert with paywalls and closed improvements. AGPL §13 requires source of modified network-deployed versions to be offered to their users.
2. **Engine compatibility.** Highest-quality options include Ghostscript (AGPL) and PyMuPDF (AGPL, in-process). An AGPL project can use them freely; an Apache/MIT project cannot import PyMuPDF without effectively becoming AGPL.
3. **GPL interoperability.** GPLv3 components (Calibre, FFmpeg GPL builds, Poppler) can be combined/distributed alongside AGPLv3 code (GPLv3 §13 / AGPLv3 §13 explicitly allow combination).
4. **User freedom is unaffected.** Converting files does not place any licence on the files; clients calling the REST API are not "derived works".

## Trade-offs accepted
- Some companies prohibit AGPL dependencies → they can still run it unmodified, or self-host.
- Contributors must accept AGPL; DCO keeps the barrier low (no CLA). Note: without a CLA, the project cannot later relicense to permissive terms.

## Alternatives
- **GPL-3.0-or-later** — choose if founder wants to allow closed hosted modifications.
- **Apache-2.0** — choose if maximising corporate adoption matters more than preventing paywalled forks; then avoid PyMuPDF and treat Ghostscript strictly as an optional external tool.

⚠ Legal review recommended for: distributing GPL FFmpeg builds in the desktop installer, codec patents (ADR-010), trademark of "OpenConvert".
