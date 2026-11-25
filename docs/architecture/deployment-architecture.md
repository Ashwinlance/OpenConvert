# Deployment Architecture

All three modes run the **same `openconvert-core` and the same SPA**. Differences are confined to packaging, auth, storage location and policy defaults.

| Concern | Web (public instance) | Desktop (Tauri) | Self-hosted |
|---|---|---|---|
| Who processes | server workers | the user's machine | the owner's server(s) |
| Network needed | yes | **no** after install & engine provisioning | LAN only; no calls to OpenConvert infra |
| Server process | `openconvert-server` behind reverse proxy (Caddy/nginx, TLS) | same server frozen with PyInstaller as a Tauri **sidecar**, bound to `127.0.0.1:<random>` | `docker compose up` (server + worker + optional Postgres/Redis) |
| Auth | anonymous sessions + optional accounts | per-launch random bearer token passed by Tauri to the webview; rejects other origins | optional accounts (local password, OIDC later), admin role |
| DB | Postgres | SQLite in app-data dir | SQLite default, Postgres optional |
| Storage | local disk / S3-compatible (MinIO) | user-chosen folders; outputs written next to input or to chosen dir | local volume / S3-compatible |
| Queue | DB-backed; Redis optional for multi-node | in-process | DB-backed; Redis optional |
| Retention | default 1 h, then purge | user's files never deleted; only temp scratch purged | admin-configurable |
| Engines | Debian container image with pinned engines | per-OS bundles; heavy engines (LibreOffice, Calibre) **provisioned once** (download or detect existing install), then offline | same container image |
| Limits | admin policy (size, concurrency, rate limits) | auto from CPU cores/RAM/disk; user-editable | admin policy |
| Isolation | per-job container or bubblewrap/nsjail, no network | OS-level: Job Objects (Windows), rlimits (macOS/Linux); same user privileges | as web |
| Updates | image tags | Tauri updater (signed) — **opt-in** | image tags |

## Desktop file access

- Files chosen through native dialogs or drag-and-drop; Tauri capabilities restrict FS access to granted paths.
- No upload: the server receives *paths*, copies into a private scratch dir, processes, writes output to the chosen destination. Desktop UI shows "Processed locally — nothing left your computer."

## Engine provisioning (desktop)

| Engine | Strategy |
|---|---|
| FFmpeg, Pillow, pypdf, qpdf, 7-Zip/libarchive, Tesseract (eng) | bundled (~120 MB total, platform-specific) |
| LibreOffice, Calibre, Ghostscript | detect existing install; else one-time optional download with checksum + signature verification, then offline |

## Self-host topology

```
reverse proxy (TLS) → server (FastAPI, N uvicorn workers)
                       ├─ DB (SQLite file | Postgres)
                       ├─ storage volume | MinIO
                       └─ worker container(s) — no network, read-only rootfs, tmpfs scratch, cgroup CPU/mem limits
```
Workers poll the DB queue (`SELECT … FOR UPDATE SKIP LOCKED` on Postgres; single-writer lock on SQLite).
