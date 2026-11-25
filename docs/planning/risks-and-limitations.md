# Risks & Limitations

| ID | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Codec patent exposure for shipped H.264/HEVC/AAC binaries | Med | High | legal review; royalty-free defaults; OS codecs on desktop; BYO FFmpeg for self-host |
| R2 | AGPL deters some adopters | Med | Med | clear FAQ: using the app/API does not affect user files or client code |
| R3 | Desktop installer size (LibreOffice + Calibre ≈ 600 MB) | High | Med | on-demand provisioning; detect existing installs |
| R4 | PDF→Word fidelity below commercial tools | High | Med | set expectations in UI; evaluate engines; community contributions |
| R5 | Engine CVEs (Ghostscript, FFmpeg, ImageMagick) | High | High | sandbox, pin & auto-update, Trivy scanning, minimal engine set |
| R6 | Windows sandboxing weaker than Linux | Med | Med | Job Objects + limits; desktop threat model (user's own files) documented |
| R7 | Public web instance abuse (bandwidth, illegal content) | Med | High | rate limits, short retention, admin policy; public instance is optional |
| R8 | Name/trademark "OpenConvert" conflicts | Unknown | High | founder to run trademark & domain search before launch |
| R9 | Scope breadth vs quality | High | Med | registry lists only verified capabilities; milestone gates |

## Known limitations of this research (Phase 1)
- FreeConvert per-tool settings inspected only for PNG→JPG and Compress PDF.
- FreeConvert's website upload/progress requests not captured (buffer loss; capture stopped by founder).
- No logged-in or paid features inspected (intentional).
- Only Pillow, FFmpeg (4.2.2), pypdf and Python archive modules executed locally; other engines documented only.
- Spike results are from one Windows 11 machine.

## Known issues
- **KI-001** FFmpeg 4.2.2 (imageio-ffmpeg) produces HEVC/MKV output with non-monotonic DTS on decode. Mitigation: pin a current FFmpeg (ADR-007).
- **KI-002** pypdf AES encryption requires the `cryptography` package; must be a hard dependency.
