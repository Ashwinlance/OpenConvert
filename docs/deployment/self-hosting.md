# Self-hosting OpenConvert

One command runs the whole stack on your own machine or server. It makes **no calls to OpenConvert-operated infrastructure**.

## 1. Build the image (once, and after updates)

```powershell
cd apps/web; npm ci; npm run build; cd ../..
python infrastructure/docker/fetch_wheels.py --out build/wheels
docker build --build-context wheels=build/wheels -f infrastructure/docker/Dockerfile -t openconvert:dev .
```

- Python packages come from a wheelhouse built on the host (ADR-014). The build works behind TLS-inspecting antivirus or proxies without disabling certificate checks, and can run offline once the wheelhouse exists.
- On Windows, if your checkout path is long, use a short wheelhouse path (for example `--out C:\ocw`) and pass the same path to `--build-context`. Set `OPENCONVERT_WHEELS` for Compose.
- To build without Calibre (saves about 600 MB), add `--build-arg INCLUDE_CALIBRE=0`.

## 2. Run

```powershell
Copy-Item .env.example .env      # then edit
docker compose up -d
```

Open http://127.0.0.1:8765. The default binds to localhost only. To expose the server, put a TLS reverse proxy (Caddy or nginx) in front, set `OPENCONVERT_BIND=0.0.0.0` and `OPENCONVERT_SECURE_COOKIES=1`, and consider `OPENCONVERT_AUTH_TOKEN` for a private install.

Check that it works:
```powershell
python infrastructure/compose/smoke_test.py http://127.0.0.1:8765
docker compose exec worker openconvert engines
```

## 3. Topology

| Container | Network | Hardening |
|---|---|---|
| `server` | `frontend` (published port) + `backend` | Read-only root, no capabilities, no-new-privileges, 1 GB memory. **Runs no conversions** (`RUN_WORKERS=0`) |
| `worker` (×N) | `backend` only (**internal: no internet**) | Read-only root, no capabilities, no-new-privileges, uid 10001, cgroup memory, CPU and pid limits, tmpfs `/tmp`. Inside: a per-task sandbox (timeouts, rlimits, process-tree kill) |
| `postgres` (optional) | `backend` | Official image |

All containers share the `ocdata` volume (uploads, outputs, per-task scratch, the SQLite database and the download-signing key).

## 4. Scale and size

- More throughput: `docker compose up -d --scale worker=3`. Jobs are spread across workers. With several workers, use PostgreSQL.
- Per-worker settings: `OPENCONVERT_SLOTS_PER_WORKER` (parallel tasks), `OPENCONVERT_WORKER_CPUS` and `OPENCONVERT_WORKER_MEM` (cgroup), and `OPENCONVERT_TASK_MEMORY_MB` and `OPENCONVERT_TASK_TIMEOUT_S` (per task).
- PostgreSQL:
  ```powershell
  docker compose -f compose.yaml -f compose.postgres.yaml up -d
  ```
  This needs `OPENCONVERT_PG_PASSWORD` in `.env`.

## 5. Privacy and retention
- Uploads and results are deleted after `OPENCONVERT_RETENTION_S` (default 1 h).
- Download links expire after 15 minutes.
- PDF passwords are wiped from the database when a job ends.
- No analytics or third-party requests.

## 6. Operations
- **Crash recovery:**
  - A worker that dies mid-job stops heartbeating. The server's janitor re-queues its jobs after the staleness window (120 s plus up to 60 s for the janitor), and another worker finishes them.
  - A graceful stop (`docker compose stop worker`) re-queues jobs immediately.
- **Backups:**
  - Converted files are temporary by design.
  - Back up `secret.key` (download links) and, if you use it, the PostgreSQL volume (job history).
  - Losing them only invalidates live links and history.
- **Upgrades:** rebuild the image, then run `docker compose up -d`. The database schema upgrades itself (schema version 2).
- **Logs:** `docker compose logs -f server worker`. Filenames and file contents are not logged.

## 7. Licences of the shipped image
The image contains GPL (FFmpeg build, Calibre), AGPL (Ghostscript) and LGPL/MPL components from Debian. If you **redistribute** the image, you must also make the corresponding source available; Debian source packages satisfy this (`apt-get source <pkg>`). See `docs/research/licensing-matrix.md` §4.
