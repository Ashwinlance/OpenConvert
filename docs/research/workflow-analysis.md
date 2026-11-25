# FreeConvert — Workflow & Network Analysis

## 1. Black-box conversion test (executed)

| Step | Observation | Label |
|---|---|---|
| Input | Synthetic 320×200 PNG generated in-page via `<canvas>` (our own content), injected into the page's file input | CONFIRMED |
| After selection | File row appears: filename, size shown as "2.10 KB", "Output:" dropdown pre-set to JPG, gear (advanced settings), "Convert" button, counter "Added 1 files" | CONFIRMED |
| Size display | Page showed 2.10 KB for a Blob our script measured at 4,305 bytes on the first attempt; the second injection created a different (smaller) canvas, so the mismatch is **not** evidence of a bug | INFERRED (different files) |
| Start | Clicking Convert changed the route to `/png-to-jpg/download` (client-side, no full reload) | CONFIRMED |
| Progress text | "Creating Job" → "Done" | CONFIRMED |
| Time to Done | ≈15 s wall clock from click (page heavily loaded with ad auctions; not a server benchmark) | CONFIRMED measurement, not representative |
| Completion | "Download" and "Convert More" buttons, notice "Converted files are automatically deleted after 8 hours…", upsell/donate/share blocks | CONFIRMED |
| Output verification | **Not performed** — download not executed (avoid saving third-party files; first pass focused on network) | — |

## 2. Requests observed (Resource Timing, query strings and IDs removed)

| Host / path | Purpose (best reading) | Label |
|---|---|---|
| `api.freeconvert.com/v1/account/guest` | Guest session/account bootstrap | INFERRED from name |
| `notification.freeconvert.com/auth/session` | Auth for the notification (socket) service | INFERRED; docs confirm Socket.IO host |
| `api.freeconvert.com/v1/query/view/conversion-support` | Fetch conversion capability matrix for UI dropdowns | INFERRED from name |
| `api.freeconvert.com/v1/process/user/free-subscription` | Free-tier quota state | INFERRED from name |
| `api.freeconvert.com/v1/server/settings/guest_minutes_per_task` | Per-task minute limit for guests (matches "5 minutes per file" FAQ) | INFERRED |
| `api.freeconvert.com/v1/query/view/reviews/` | Review widget content | INFERRED |

**Not captured:** the job-creation, upload and task-status requests. The tab's network buffer dropped them before they were read, and the founder stopped the second capture attempt. Therefore the website's upload transport (direct vs presigned storage vs multipart) and its progress mechanism (polling vs WebSocket) are **UNKNOWN for the website**.

## 3. Documented public API model (from `/api/v1/` docs — CONFIRMED as documentation)

- Base URL `https://api.freeconvert.com/v1/`, Bearer API key.
- **Job = graph of named tasks.** Task kinds: *import* (`import/upload`, `import/url`, S3…), *processing* (`convert`, `compress`, `merge`), *export* (`export/url`, S3…). Tasks reference predecessors with `input`.
- Device upload is **two-step**: `POST /process/import/upload` returns an upload URL plus form parameters; client then uploads the file there. (Consistent with presigned/delegated upload; the storage provider is UNKNOWN.)
- Status delivery: **webhooks** (`job.created`, `job.success`, `job.failed`; HMAC-SHA256 `FreeConvert-Signature`; 3 retries at 30-min intervals; HTTP 410 disables) and **Socket.IO** at `notification.freeconvert.com` (`subscribe job.{id}` / `task.{id}`, events `task_started`, `job_started`, …). Docs advise calling "Show job" after subscribing to avoid a race.
- Errors: 400/401/402/403/404/405/406/429/500; failed tasks carry `result.errorCode` (e.g. `upload_timeout`, `engine_timeout`) and `msg`.
- POSSIBLE: the website uses the same job/task API as public clients (path prefixes match). Not verified.

## 4. Lessons for OpenConvert

1. The **job-of-tasks graph** is a good, proven abstraction (import → process → export, multi-step). We adopt the *concept* with our own schema (see conversion-engine-design.md).
2. Capability matrix served from an API (`conversion-support`) rather than hard-coded in the UI → matches our registry-driven design.
3. Push (socket) + pull (show job) together avoids lost-update races — we use SSE + polling fallback.
4. Their limits are **commercial** (minutes, size, ads). Ours will be **hardware/admin policy** only.
