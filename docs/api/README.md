# OpenConvert REST API (v1)

The same API is used in web, self-hosted and desktop modes. Interactive OpenAPI docs are served at `/api/docs` by every running server.

## Auth model
- **Session mode (default):** the first API call sets an `oc_session` cookie (HttpOnly, SameSite=Lax). Every object belongs to its session. Other sessions get `404`.
- **Token mode:** when `OPENCONVERT_SERVER_AUTH_TOKEN` is set, every call needs `Authorization: Bearer <token>`. This is for desktop and private installs.
- **CSRF:** `POST`, `PUT`, `PATCH` and `DELETE` need the header `X-OpenConvert-Request: 1`.
- `GET /api/v1/health` is public. Downloads are authorised by their signed URL.

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Liveness, version and queue length |
| GET | `/api/v1/config` | Retention, upload limit, download TTL, worker count and resource policy |
| GET | `/api/v1/engines` | Engines, versions, licences and availability |
| GET | `/api/v1/formats` | Known formats |
| GET | `/api/v1/capabilities[?source=png]` | Everything this host can do, with a JSON-Schema of options per capability |
| POST | `/api/v1/files` | Upload. The raw body is the file; send `X-Filename: <url-encoded name>`. Returns `id`, the format detected from the file's **content**, and the operations available for it |
| DELETE | `/api/v1/files/{id}` | Delete an upload now |
| POST | `/api/v1/jobs` | `{operation, file_ids, target?, options?}`. Validated immediately; a bad request gets `400` with a precise `error_code` |
| GET | `/api/v1/jobs` | Session history |
| GET | `/api/v1/jobs/{id}` | Job status, real progress, verified outputs with fresh signed `download_url`s |
| GET | `/api/v1/jobs/{id}/events` | Server-sent events (`event: job`) until the job reaches a terminal state |
| POST | `/api/v1/jobs/{id}/cancel` | Cancel a queued or running job |
| DELETE | `/api/v1/jobs/{id}` | Delete the job's outputs now |
| GET | `/api/v1/downloads/{file_id}?exp=&sig=` | Signed, short-lived download (default 15 min) |

## Job states
`queued → ingesting → validating → running → verifying → completed` and the terminal states `rejected`, `failed`, `cancelled`, `expired`. Jobs that were running when the server stopped are re-queued on start-up.

## Error format
```json
{ "error_code": "unsupported_pair", "message": "cannot convert png to docx (possible: jpg, png, webp, …)" }
```
Codes are stable API and are listed in `packages/core/src/openconvert/errors.py`. The server adds `csrf`, `unauthorized`, `not_found`, `rate_limited`, `link_expired`, `conflict` and `input_expired`.

## Example (PowerShell)
```powershell
$s = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$h = @{ "X-OpenConvert-Request" = "1"; "X-Filename" = "photo.png" }
$f = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/api/v1/files -InFile photo.png -Headers $h -WebSession $s
$body = @{ operation = "convert"; file_ids = @($f.id); target = "webp"; options = @{ quality = 80 } } | ConvertTo-Json
$j = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/api/v1/jobs -Body $body -ContentType application/json -Headers @{ "X-OpenConvert-Request" = "1" } -WebSession $s
```
