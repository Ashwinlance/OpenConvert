# Public contact and vulnerability disclosure: proposal

**Status: founder action required.** Nothing here exists yet. No address has been created, no domain registered, no key generated. Personal contact details must **not** be published. The project needs dedicated, role-based channels that can be handed over to other maintainers.

## 1. Proposed channels
| Purpose | Proposed channel | Notes |
|---|---|---|
| Security reports (primary) | GitHub private vulnerability reporting | Free. Enable it in the repository settings when the repository becomes public. Reports are visible only to maintainers. |
| Security reports (alternative) | `security@<project-domain>` | Role address forwarding to at least two maintainers once there are two. Publish an OpenPGP key (fingerprint in SECURITY.md). |
| General / licence / source requests | `contact@<project-domain>` | Also the contact named in `SOURCE-OFFER.txt` (GPL written offer for FFmpeg). |
| Bugs, questions, ideas | GitHub Issues and Discussions | Issue templates must warn against attaching private files. |

The `<project-domain>` depends on the trademark/name decision (`TRADEMARK_REVIEW.md`). Do not buy a domain before that decision. A neutral option that doesn't depend on the name is a free mail provider's role mailbox (e.g. `openconvert.security@…`). Use it only as an interim measure, never the founder's personal address or phone number.

**Placeholders used in the repository** until the founder confirms real addresses:
- `<SECURITY-CONTACT>` in SECURITY.md;
- `<PROJECT-CONTACT>` in SUPPORT.md;
- "contact address to be decided" in SOURCE-OFFER.txt.

The release checklist blocks publication while any placeholder remains.

## 2. Disclosure policy (summary of SECURITY.md)
- Private report → acknowledgement within 3 working days → assessment within 7 days → fix plan within 14 days.
- Coordinated disclosure at fix release, or at 90 days, whichever comes first.
- Credit to reporters, a GitHub Security Advisory, and a CVE where appropriate.
- Safe harbour for good-faith research limited to the researcher's own installation.
- Engine vulnerabilities go upstream. OpenConvert-specific exposure is reported to us.

## 3. Response process (internal)
1. **Triage owner:** the founder, until a second maintainer exists. Check the private reports at least twice a week.
2. Reproduce the problem in a private fork or a private advisory fork. Never discuss details in public issues.
3. Assess severity with CVSS v4. Decide which supported versions are affected.
4. Fix, add a regression test, and release. Publish the advisory and credit the reporter.
5. If user data may have been exposed in the hosted web mode, there are notification duties (for example India's DPDP Act 2023 and the GDPR for EU users). ⚖ Counsel must confirm these before a hosted service is offered.

## 4. Founder checklist
- [ ] Decide the project domain (after trademark advice) and create `security@` and `contact@` role addresses.
- [ ] Generate an OpenPGP key for `security@`. Keep the private key off shared machines and publish the fingerprint.
- [ ] Replace the placeholders in SECURITY.md, SUPPORT.md and SOURCE-OFFER.txt.
- [ ] When publishing: enable private vulnerability reporting, add issue templates, enable Discussions.
