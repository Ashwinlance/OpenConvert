# Security & Privacy Model

## 1. Trust boundaries

| Boundary | Web / self-host | Desktop |
|---|---|---|
| Uploader → server | untrusted users, untrusted files | the user is trusted; **files are still untrusted** (downloaded attachments etc.) |
| Server → engine | engine parses hostile bytes → assume it can be compromised | same |
| Engine → host | must not reach network, other jobs, or secrets | must not reach network; runs as the user |
| Local API (desktop) | — | other local processes/websites are untrusted → token + Origin check |

## 2. Threat model

| Threat | Example | Controls |
|---|---|---|
| Malicious file exploits parser | crafted MP4/PDF/TIFF hitting a CVE | sandboxed worker (no network, read-only rootfs, seccomp, non-root, tmpfs scratch); pinned, patched engines; dependency scanning |
| Path traversal | upload name `../../etc/passwd`; archive member `../x` | names never used as paths (uuid keys); archive members resolved and checked `is_relative_to(dest)` (verified in spike); tar `filter="data"` |
| Symlink / hardlink tricks in archives | member links to `/` | reject links unless both ends inside dest; tar data filter |
| Decompression bomb | 50 MB of zeros → 49 KB zip; 100k×100k PNG | header-declared size & ratio limits (spike: 1029× detected); Pillow `MAX_IMAGE_PIXELS` as error; per-task disk quota |
| Shell injection | filename `a.mp4; rm -rf /` | argv lists only, `shell=False` everywhere (lint rule bans `shell=True`); `--` before file args; files referred by our own safe names |
| Option injection | user value `-f lavfi` passed as option | options typed via JSON Schema → enums/ints → fixed argv fragments; no free-text passthrough |
| SSRF via media | HLS/concat playlist referencing `http://169.254.169.254` | FFmpeg `-protocol_whitelist file,pipe`; workers have no network; URL import (later) via allow-listed fetcher with IP-range blocking |
| LibreOffice macros / external links | doc auto-runs macro, fetches remote image | macro security max, `--norestore`, separate profile per job, no network |
| Ghostscript PostScript escape | historic `-dSAFER` bypass CVEs | always `-dSAFER`, current version, sandbox |
| Resource exhaustion | 4K 3-hour video, fork bomb | per-task CPU-time & wall timeouts, memory cgroup/Job Object, max output size, concurrency limit, upload rate limits |
| Cross-user file access | guessable download URLs | random 128-bit IDs + owner check + short-lived signed URLs (HMAC, expiry) |
| Temp-file exposure | other local users read scratch | 0700 scratch dirs, purge on completion, no world-readable temp |
| Desktop local API abuse | malicious website calls `127.0.0.1:port` | random port + per-launch token, strict CORS/Origin = Tauri origin only, no DNS-rebinding (Host header check) |
| Supply chain | compromised dependency | lockfiles with hashes, pinned engine checksums, `pip-audit`/`npm audit`/Trivy in CI, signed releases |
| Privacy leak | analytics, logs with names | no third-party scripts; filenames hashed in logs; retention defaults |

## 3. Sandbox implementations

| Platform | Mechanism |
|---|---|
| Linux server / Docker | worker container: `--network none`, `--read-only`, `--cap-drop ALL`, `--security-opt no-new-privileges`, default seccomp, cgroup cpu/mem/pids limits, tmpfs scratch; optional bubblewrap/nsjail per task |
| Linux/macOS desktop | `setrlimit` (CPU, AS, FSIZE, NPROC), new session/process group; macOS sandbox profile later |
| Windows desktop | Job Objects (memory, CPU rate, kill-on-close, no breakaway); low-integrity token investigated in Phase 3 |

## 4. File validation pipeline

1. Stream to disk with size cap and SHA-256.
2. Sniff magic bytes (spike verified: a PNG renamed `.pdf` is detected as PNG) → `detected_format`; extension is a hint only.
3. Format-specific light parse (dimensions, duration, page count) inside the sandbox.
4. Reject on mismatch between requested tool and detected format; never "trust and try".

## 5. Auth (self-host multi-user)

argon2id passwords, HttpOnly SameSite=Lax cookies + CSRF token for cookie auth, bearer tokens for API, rate limiting per IP/user, admin role for policy. OIDC later.

## 6. Verified in M3 (inside the running worker container)
No internet route and no DNS (internal network); read-only root filesystem; uid 10001; effective capabilities 0; NoNewPrivs=1; cgroup memory 4 GiB, pids 512, cpu 4. Only `/data` and `/tmp` are writable. Per task (inside that container): wall-clock timeout, `RLIMIT_AS` = 4 × task memory (ADR-016, not for Calibre), CPU-seconds = timeout × cores, `RLIMIT_FSIZE`, no core dumps, process-group kill. Evidence: `docs/testing/m3-test-report.md`.
