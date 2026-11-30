"""FastAPI application: the REST API shared by web, self-hosted and desktop modes."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict, replace
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from openconvert import __version__ as core_version
from openconvert import errors as E
from openconvert import formats
from openconvert.errors import ConversionError
from openconvert.options import validate
from openconvert.policy import Policy
from openconvert.registry import Registry
from openconvert.runner import Runner
from pydantic import BaseModel, Field

from . import __version__
from .security import CSRF_HEADER, SESSION_COOKIE, RateLimiter, Signer, new_session_id, owner_of, token_matches
from .settings import Settings, load_secret
from .store import TERMINAL, dumps, open_store
from .worker_pool import Janitor, WorkerPool, display_name

log = logging.getLogger("openconvert.server")
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC_API = {"/api/v1/health"}
CSP = ("default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; font-src 'self'; "
       "connect-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; "
       "object-src 'none'")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


class JobIn(BaseModel):
    operation: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9-]+$")
    file_ids: list[str] = Field(min_length=1, max_length=500)
    target: str | None = Field(default=None, max_length=20)
    options: dict = Field(default_factory=dict)


def create_app(settings: Settings | None = None, registry: Registry | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    data_dir = settings.data_dir
    (data_dir / "uploads").mkdir(parents=True, exist_ok=True)
    (data_dir / "scratch").mkdir(parents=True, exist_ok=True)
    if settings.desktop:
        # The desktop sidecar is the only process using this folder and no task has started yet:
        # anything here is left over from a killed run (working copies of user files).
        for leftover in (data_dir / "scratch").iterdir():
            if leftover.is_dir():
                shutil.rmtree(leftover, ignore_errors=True)
            else:
                leftover.unlink(missing_ok=True)
    store = open_store(data_dir, settings.database_url)
    policy = replace(Policy.from_env(), max_input_bytes=settings.max_upload_bytes)
    registry = registry or Registry.build()
    runner = Runner(registry, policy, scratch_root=data_dir / "scratch")
    workers = settings.workers or policy.concurrency
    pool = WorkerPool(store, runner, data_dir, settings.retention_s, workers)
    janitor = Janitor(store, settings.janitor_interval_s, scratch_root=data_dir / "scratch",
                      scratch_max_age_s=max(2 * policy.task_timeout_s, 6 * 3600))
    signer = Signer(load_secret(data_dir))
    upload_limit = RateLimiter(settings.uploads_per_minute)
    allowed_hosts = {h.strip().lower() for h in settings.allowed_hosts.split(",") if h.strip()}
    job_limit = RateLimiter(settings.jobs_per_minute)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.run_workers:
            pool.start()
        janitor.start()
        yield
        janitor.stop()
        if settings.run_workers:
            pool.stop()

    app = FastAPI(title="OpenConvert API", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.state.settings, app.state.store, app.state.pool = settings, store, pool
    app.state.janitor, app.state.signer, app.state.registry = janitor, signer, registry

    # ------------------------------------------------------------------ middleware
    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        new_cookie = None
        if allowed_hosts and request.headers.get("host", "").lower() not in allowed_hosts:
            # DNS-rebinding guard: a malicious website resolving its own name to 127.0.0.1 gets nothing.
            return _err(421, "bad_host", "unexpected Host header")
        if path.startswith("/api/") and path not in PUBLIC_API and not path.startswith("/api/v1/downloads/") \
                and path not in ("/api/docs", "/api/openapi.json"):
            if settings.auth_token:
                auth = request.headers.get("authorization", "")
                given = auth[7:] if auth.lower().startswith("bearer ") else None
                if not token_matches(given, settings.auth_token):
                    return _err(401, "unauthorized", "missing or invalid bearer token")
                request.state.owner = "token"
            else:
                sid = request.cookies.get(SESSION_COOKIE)
                if not sid or len(sid) > 100:
                    sid = new_session_id()
                    new_cookie = sid
                request.state.owner = owner_of(sid)
                if request.method in UNSAFE and request.headers.get(CSRF_HEADER) != "1":
                    return _err(403, "csrf", f"missing {CSRF_HEADER} header")
        try:
            response = await call_next(request)
        except ApiError as e:  # pragma: no cover - handled by exception handlers below
            response = _err(e.status, e.code, e.message)
        if new_cookie:
            response.set_cookie(SESSION_COOKIE, new_cookie, httponly=True, samesite="lax",
                                secure=settings.secure_cookies, max_age=30 * 24 * 3600, path="/")
        h = response.headers
        h.setdefault("Content-Security-Policy", CSP)
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("Referrer-Policy", "no-referrer")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), interest-cohort=()")
        if path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, e: ApiError):
        return _err(e.status, e.code, e.message)

    @app.exception_handler(ConversionError)
    async def _conv_error(_: Request, e: ConversionError):
        return _err(413 if e.code == E.INPUT_TOO_LARGE else 400, e.code, e.message)

    # ------------------------------------------------------------------ views
    def file_view(f) -> dict:
        fmt = f["fmt"]
        info = formats.FORMATS.get(fmt) if fmt else None
        return {"id": f["id"], "name": f["name"], "size": f["size"], "format": fmt,
                "label": info.label if info else None, "kind": info.kind if info else None,
                "expires_at": f["expires_at"]}

    def job_view(j) -> dict:
        outs = []
        if j["status"] == "completed":
            exp = int(time.time()) + settings.download_ttl_s
            for f in store.job_files(j["id"]):
                outs.append({**file_view(f), "observed": json.loads(f["meta_json"] or "{}"),
                             "download_url": f"/api/v1/downloads/{f['id']}?exp={exp}&sig={signer.sign(f['id'], exp)}"})
        inputs = []
        for fid in json.loads(j["file_ids_json"]):
            f = store.get_file(fid)
            inputs.append(file_view(f) if f else {"id": fid, "name": None, "expired": True})
        opts = json.loads(j["public_options_json"]) if j["public_options_json"] else \
            {k: ("***" if "password" in k else v) for k, v in json.loads(j["options_json"]).items()}
        return {"id": j["id"], "status": j["status"], "operation": j["operation"], "target": j["target"],
                "options": opts, "progress": round(j["progress"], 4), "attempts": j["attempts"],
                "engine": j["engine"], "engine_version": j["engine_version"],
                "error_code": j["error_code"], "error": j["error"],
                "created_at": j["created_at"], "started_at": j["started_at"], "finished_at": j["finished_at"],
                "expires_at": j["expires_at"], "inputs": inputs, "outputs": outs}

    def owned_job(request: Request, job_id: str):
        j = store.get_job(job_id, request.state.owner)
        if j is None:
            raise ApiError(404, "not_found", "job not found")  # same answer for other users' jobs
        return j

    # ------------------------------------------------------------------ meta
    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "version": __version__, "core": core_version, "queued": store.count_queued()}

    @app.get("/api/v1/config")
    def config():
        return {"retention_s": settings.retention_s, "download_ttl_s": settings.download_ttl_s,
                "max_upload_bytes": settings.max_upload_bytes,
                "workers": workers if settings.run_workers else "external",
                "auth": "token" if settings.auth_token else "session",
                "mode": "desktop" if settings.desktop else "server",
                "policy": {k: v for k, v in asdict(policy).items()}}

    @app.get("/api/v1/engines")
    def engines():
        return [{"id": e.id, "available": e.available, "version": e.version, "licence": e.licence,
                 "reason": e.reason} for e in registry.engines.values()]

    @app.get("/api/v1/formats")
    def list_formats():
        return [{"id": f.id, "kind": f.kind, "label": f.label, "extensions": list(f.exts), "mime": f.mime}
                for f in formats.FORMATS.values() if f.id != "bin"]

    @app.get("/api/v1/capabilities")
    def capabilities(source: str | None = None):
        if source:
            fmt = formats.canonical(source) or source
            return {"format": fmt, "operations": registry.targets(fmt)}
        return [{"engine": c.engine, "operation": c.operation, "inputs": list(c.inputs), "outputs": list(c.outputs),
                 "options": c.options, "description": c.description, "multi_input": c.multi_input,
                 "min_inputs": c.min_inputs} for c in registry.capabilities]

    # ------------------------------------------------------------------ uploads
    @app.post("/api/v1/files", status_code=201)
    async def upload(request: Request):
        owner = request.state.owner
        if not upload_limit.allow(owner):
            raise ApiError(429, "rate_limited", "too many uploads per minute; try again shortly")
        raw_name = unquote(request.headers.get("x-filename", "upload"))[:500]
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > settings.max_upload_bytes:
            raise ApiError(413, E.INPUT_TOO_LARGE, f"file exceeds {settings.max_upload_bytes} bytes")
        fid = uuid.uuid4().hex
        path = data_dir / "uploads" / fid[:2] / fid
        path.parent.mkdir(parents=True, exist_ok=True)
        h, size = hashlib.sha256(), 0
        try:
            with open(path, "xb") as fh:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > settings.max_upload_bytes:
                        raise ApiError(413, E.INPUT_TOO_LARGE, f"file exceeds {settings.max_upload_bytes} bytes")
                    h.update(chunk)
                    fh.write(chunk)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        if size == 0:
            path.unlink(missing_ok=True)
            raise ApiError(400, E.INVALID_OPTIONS, "empty file")
        fmt = formats.sniff(path, raw_name)
        now = time.time()
        store.add_file(id=fid, owner=owner, role="upload", job_id=None, path=str(path), name=display_name(raw_name),
                       size=size, sha256=h.hexdigest(), fmt=fmt, meta_json=None, created_at=now,
                       expires_at=now + settings.retention_s)
        view = file_view(store.get_file(fid))
        view["operations"] = registry.targets(fmt or "bin")
        return view

    @app.delete("/api/v1/files/{file_id}", status_code=204)
    def delete_file(request: Request, file_id: str):
        f = store.get_file(file_id, request.state.owner)
        if f is None:
            raise ApiError(404, "not_found", "file not found")
        Path(f["path"]).unlink(missing_ok=True)
        store.delete_file_row(file_id)
        return Response(status_code=204)

    # ------------------------------------------------------------------ jobs
    @app.post("/api/v1/jobs", status_code=201)
    def create_job(request: Request, body: JobIn):
        owner = request.state.owner
        if not job_limit.allow(owner):
            raise ApiError(429, "rate_limited", "too many jobs per minute; try again shortly")
        files = []
        for fid in body.file_ids:
            f = store.get_file(fid, owner)
            if f is None or f["role"] != "upload":
                raise ApiError(404, "not_found", f"file {fid} not found or expired")
            files.append(f)
        fmts = [f["fmt"] or "bin" for f in files]
        target = formats.canonical(body.target) if body.target and body.target != "directory" else body.target
        if body.target and target is None:
            raise ApiError(400, E.UNSUPPORTED_PAIR, f"unknown target format {body.target!r}")
        if "bin" in fmts and not any(c.operation == body.operation and c.accepts("bin") for c in registry.capabilities):
            raise ApiError(400, E.UNSUPPORTED_FORMAT, "unrecognised file content")
        cap, resolved = registry.find(body.operation, fmts, target)   # 400 with precise code on failure
        opts = validate(cap.options, body.options)
        now = time.time()
        jid = uuid.uuid4().hex
        public = {k: ("***" if "password" in k else v) for k, v in opts.items()}
        store.add_job(id=jid, owner=owner, status="queued", operation=body.operation, target=resolved,
                      options_json=dumps(opts), file_ids_json=dumps(body.file_ids), engine=cap.engine,
                      public_options_json=dumps(public), created_at=now, expires_at=now + settings.retention_s)
        pool.notify()
        return job_view(store.get_job(jid))

    @app.get("/api/v1/jobs")
    def list_jobs(request: Request, limit: int = 100):
        return [job_view(j) for j in store.list_jobs(request.state.owner, max(1, min(limit, 500)))]

    @app.get("/api/v1/jobs/{job_id}")
    def get_job(request: Request, job_id: str):
        return job_view(owned_job(request, job_id))

    @app.post("/api/v1/jobs/{job_id}/cancel")
    def cancel_job(request: Request, job_id: str):
        j = owned_job(request, job_id)
        if j["status"] in TERMINAL:
            raise ApiError(409, "conflict", f"job already {j['status']}")
        pool.cancel(job_id)
        return job_view(store.get_job(job_id))

    @app.delete("/api/v1/jobs/{job_id}", status_code=204)
    def delete_job(request: Request, job_id: str):
        j = owned_job(request, job_id)
        if j["status"] not in TERMINAL:
            pool.cancel(job_id)
        for f in store.job_files(job_id):
            Path(f["path"]).unlink(missing_ok=True)
            store.delete_file_row(f["id"])
        store.update_job(job_id, status="expired" if j["status"] in TERMINAL else j["status"],
                         expires_at=time.time(), options_json="{}")
        return Response(status_code=204)

    @app.get("/api/v1/jobs/{job_id}/events")
    async def job_events(request: Request, job_id: str):
        owned_job(request, job_id)

        async def stream():
            last, beat = None, time.monotonic()
            while True:
                if await request.is_disconnected():
                    return
                j = store.get_job(job_id)
                view = job_view(j)
                key = (view["status"], view["progress"])
                if key != last:
                    last = key
                    yield f"event: job\ndata: {json.dumps(view)}\n\n"
                    beat = time.monotonic()
                    if view["status"] in TERMINAL:
                        return
                elif time.monotonic() - beat > 15:
                    yield ": keep-alive\n\n"
                    beat = time.monotonic()
                await asyncio.sleep(0.25)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------------------ downloads (signed, short-lived)
    @app.get("/api/v1/downloads/{file_id}")
    def download(file_id: str, exp: int, sig: str, inline: bool = False):
        if not signer.verify(file_id, exp, sig):
            raise ApiError(403, "link_expired", "download link is invalid or expired")
        f = store.get_file(file_id)
        if f is None or f["role"] != "output" or not Path(f["path"]).is_file():
            raise ApiError(404, "not_found", "file not found or expired")
        info = formats.FORMATS.get(f["fmt"] or "")
        media = info.mime if info else "application/octet-stream"
        disp = "inline" if inline and media.startswith(("image/", "audio/", "video/")) else "attachment"
        ascii_name = f["name"].encode("ascii", "replace").decode().replace('"', "_")
        return FileResponse(f["path"], media_type=media, headers={
            "Content-Disposition": f"{disp}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(f['name'])}",
            "Cache-Control": "private, no-store"})

    # ------------------------------------------------------------------ web UI (static SPA)
    static = settings.static_dir.resolve() if settings.static_dir and settings.static_dir.is_dir() else None
    if static:
        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str):
            if full_path.startswith("api/"):
                raise ApiError(404, "not_found", "unknown API route")
            candidate = (static / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(static):
                cache = "public, max-age=31536000, immutable" if full_path.startswith("assets/") else "no-cache"
                return FileResponse(candidate, headers={"Cache-Control": cache})
            return FileResponse(static / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def _err(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error_code": code, "message": message}, status_code=status)
