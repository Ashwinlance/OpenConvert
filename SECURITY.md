# Security Policy

OpenConvert processes untrusted files. The full model is in [docs/architecture/security-and-privacy.md](docs/architecture/security-and-privacy.md). The disclosure process is described in [docs/release/CONTACT_AND_DISCLOSURE_POLICY.md](docs/release/CONTACT_AND_DISCLOSURE_POLICY.md).

> **Status:** the reporting channels below become active when the repository is published. The email address is a **placeholder**. It does not exist yet and must not be used until the project announces it.

## Reporting a vulnerability
**Please do not open a public issue, discussion or pull request for a security problem.**

1. **Preferred:** GitHub private vulnerability reporting. Use *Security* → *Report a vulnerability* on the repository. Only the maintainers can see the report.
2. **Alternative:** email `<SECURITY-CONTACT>`. *PLACEHOLDER: the founder will create a dedicated project address (proposed: `security@<project-domain>`) once the project domain is decided.* An OpenPGP key will be published with it.

Please include:
- the affected version or commit;
- the platform (desktop, web or self-hosted Docker);
- steps to reproduce;
- what an attacker gains.

If possible, attach a **minimal** proof-of-concept file. Please do not send real user data.

## What to expect
| Step | Target |
|---|---|
| Acknowledgement of your report | within 3 working days |
| First assessment (accepted / need more information / not a vulnerability) | within 7 days |
| Fix or mitigation plan with a timeline | within 14 days of acceptance |
| Coordinated public disclosure | when a fix is released, or at 90 days, whichever comes first, unless we agree otherwise |

These are targets of a small volunteer project, not guarantees. We will tell you if we expect to miss one.

## Coordinated disclosure
- We credit reporters in the release notes and the advisory, unless you prefer to stay anonymous.
- We publish a GitHub Security Advisory, and request a CVE where appropriate.
- We do not pursue or support legal action against good-faith research that follows this policy:
  - it stays within your own installation or test environment;
  - it does not access other people's data;
  - it does not degrade a service others use;
  - it gives us reasonable time to fix the problem.

## Supported versions
None yet, because nothing has been released. After the first release, only the latest release receives security fixes, until the project announces a longer support policy.

## Scope
**In scope:**
- the OpenConvert server and web UI;
- the desktop app (shell, local server, installer);
- worker sandboxing, file and archive handling, and how engines are invoked;
- the Docker image configuration;
- the release and build scripts.

**Out of scope:**
- **Vulnerabilities inside the engines themselves** (FFmpeg, LibreOffice, Ghostscript, 7-Zip and others): report them upstream. Do tell us as well if OpenConvert's configuration or invocation makes one of them exploitable, or if a bundled engine is outdated.
- Findings that need an already-compromised user account or machine.
