"""HTTP API tests against the real FastAPI app, real queue, real engines."""
from __future__ import annotations

import io
import json
import time
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from openconvert_server.app import create_app
from openconvert_server.security import CSRF_HEADER
from openconvert_server.settings import Settings
from PIL import Image
from pypdf import PdfReader

H = {CSRF_HEADER: "1"}


def make_client(tmp_path: Path, registry, **kw) -> TestClient:
    s = Settings(data_dir=tmp_path / "data", janitor_interval_s=3600, workers=2, **kw)
    return TestClient(create_app(s, registry))


@pytest.fixture()
def client(tmp_path, registry):
    with make_client(tmp_path, registry) as c:
        yield c


def upload(c: TestClient, data: bytes | Path, name: str = "file.bin", **headers):
    body = data.read_bytes() if isinstance(data, Path) else data
    return c.post("/api/v1/files", content=body, headers={**H, "X-Filename": name, **headers})


def wait(c: TestClient, job_id: str, timeout: float = 90) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        j = c.get(f"/api/v1/jobs/{job_id}").json()
        if j["status"] in ("completed", "failed", "rejected", "cancelled", "expired"):
            return j
        time.sleep(0.1)
    raise AssertionError(f"job {job_id} did not finish: {j}")


def convert(c, file_ids, operation="convert", target=None, **options):
    r = c.post("/api/v1/jobs", json={"operation": operation, "file_ids": file_ids, "target": target,
                                      "options": options}, headers=H)
    assert r.status_code == 201, r.text
    return wait(c, r.json()["id"])


# ------------------------------------------------------------------ happy paths
def test_health_meta_and_headers(client):
    r = client.get("/api/v1/health")
    assert r.json()["status"] == "ok"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    engines = client.get("/api/v1/engines").json()
    assert {e["id"] for e in engines} >= {"pillow", "ffmpeg", "pypdf", "stdlib-archive"}
    assert all("exe" not in json.dumps(e) for e in engines)  # no host paths leaked
    caps = client.get("/api/v1/capabilities").json()
    assert any(c["operation"] == "merge" for c in caps)
    assert "webp" in client.get("/api/v1/capabilities", params={"source": "png"}).json()["operations"]["convert"]
    assert client.get("/api/v1/config").json()["retention_s"] == 3600


def test_upload_detects_content_not_name(client, png_rgba):
    r = upload(client, png_rgba, "holiday.pdf")
    assert r.status_code == 201
    f = r.json()
    assert f["format"] == "png" and f["name"] == "holiday.pdf" and f["size"] == png_rgba.stat().st_size
    assert "webp" in f["operations"]["convert"] and "path" not in f
    assert "oc_session" in r.cookies or client.cookies.get("oc_session")


def test_full_conversion_and_signed_download(client, png_rgba):
    fid = upload(client, png_rgba, "pic.png").json()["id"]
    job = convert(client, [fid], target="webp", quality=70, width=320)
    assert job["status"] == "completed", job
    assert job["engine"] == "pillow" and job["progress"] == 1.0
    out = job["outputs"][0]
    assert out["name"] == "pic.webp" and out["observed"]["size"] == [320, 240]
    r = client.get(out["download_url"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert 'attachment; filename="pic.webp"' in r.headers["content-disposition"]
    assert Image.open(io.BytesIO(r.content)).size == (320, 240)


def test_merge_multiple_pdfs(client, pdf3, pdf2):
    ids = [upload(client, p, p.name).json()["id"] for p in (pdf3, pdf2)]
    job = convert(client, ids, operation="merge")
    assert job["status"] == "completed"
    pdf = client.get(job["outputs"][0]["download_url"]).content
    assert len(PdfReader(io.BytesIO(pdf)).pages) == 5


@pytest.mark.ffmpeg
def test_video_to_mp3_via_api(client, video):
    fid = upload(client, video, "clip.mp4").json()["id"]
    job = convert(client, [fid], target="mp3", audio_bitrate_kbps=128)
    assert job["status"] == "completed", job
    assert job["outputs"][0]["observed"]["streams"] == ["Audio:mp3"]


def test_extract_archive_is_delivered_as_zip(client, zip_ok):
    fid = upload(client, zip_ok, "bundle.zip").json()["id"]
    job = convert(client, [fid], operation="extract", target="directory")
    assert job["status"] == "completed"
    out = job["outputs"][0]
    assert out["format"] == "zip"
    with zipfile.ZipFile(io.BytesIO(client.get(out["download_url"]).content)) as zf:
        assert sorted(zf.namelist()) == ["data/numbers.csv", "docs/readme.txt"]


def test_pack_unknown_files(client):
    ids = [upload(client, b"plain text notes\n", "notes.txt").json()["id"],
           upload(client, b"a,b\n1,2\n", "table.csv").json()["id"]]
    job = convert(client, ids, operation="archive", target="zip")
    assert job["status"] == "completed", job
    with zipfile.ZipFile(io.BytesIO(client.get(job["outputs"][0]["download_url"]).content)) as zf:
        assert sorted(zf.namelist()) == ["notes.txt", "table.csv"]


def test_sse_stream_reports_progress_to_completion(client, png_rgba):
    fid = upload(client, png_rgba).json()["id"]
    jid = client.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "jpg"},
                      headers=H).json()["id"]
    events = []
    with client.stream("GET", f"/api/v1/jobs/{jid}/events") as r:
        assert r.headers["content-type"].startswith("text/event-stream")
        for line in r.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    assert events[-1]["status"] == "completed"
    assert [e["progress"] for e in events] == sorted(e["progress"] for e in events)


def test_history_and_delete(client, png_rgba):
    fid = upload(client, png_rgba).json()["id"]
    job = convert(client, [fid], target="gif")
    assert [j["id"] for j in client.get("/api/v1/jobs").json()] == [job["id"]]
    assert client.delete(f"/api/v1/jobs/{job['id']}", headers=H).status_code == 204
    assert client.get(job["outputs"][0]["download_url"]).status_code == 404
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["status"] == "expired"


# ------------------------------------------------------------------ validation errors are immediate and precise
@pytest.mark.parametrize("body,code", [
    ({"operation": "convert", "target": "docx"}, "unsupported_pair"),
    ({"operation": "rotate"}, "format_mismatch"),
    ({"operation": "convert", "target": "jpg", "options": {"quality": 0}}, "invalid_options"),
    ({"operation": "convert", "target": "jpg", "options": {"evil": "-f lavfi"}}, "invalid_options"),
    ({"operation": "convert", "target": "nope"}, "unsupported_pair"),
])
def test_job_validation(client, png_rgba, body, code):
    fid = upload(client, png_rgba).json()["id"]
    r = client.post("/api/v1/jobs", json={"file_ids": [fid], **body}, headers=H)
    assert r.status_code == 400 and r.json()["error_code"] == code


def test_unknown_content_rejected_for_conversion(client):
    fid = upload(client, b"#EXTM3U\nhttp://169.254.169.254/\n", "list.m3u8").json()["id"]
    r = client.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "mp4"}, headers=H)
    assert r.status_code == 400 and r.json()["error_code"] in ("unsupported_format", "format_mismatch", "unsupported_pair")


def test_bad_request_body(client):
    r = client.post("/api/v1/jobs", json={"operation": "x; rm", "file_ids": []}, headers=H)
    assert r.status_code == 422


# ------------------------------------------------------------------ security
def test_csrf_header_required(client, png_rgba):
    r = client.post("/api/v1/files", content=png_rgba.read_bytes(), headers={"X-Filename": "a.png"})
    assert r.status_code == 403 and r.json()["error_code"] == "csrf"


def test_other_sessions_cannot_see_or_use_files(tmp_path, registry, png_rgba):
    with make_client(tmp_path, registry) as alice:
        fid = upload(alice, png_rgba).json()["id"]
        job = convert(alice, [fid], target="jpg")
        bob = TestClient(alice.app)
        with bob:
            assert bob.get(f"/api/v1/jobs/{job['id']}").status_code == 404
            assert bob.get("/api/v1/jobs").json() == []
            r = bob.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "png"}, headers=H)
            assert r.status_code == 404
            assert bob.delete(f"/api/v1/files/{fid}", headers=H).status_code == 404


def test_download_signature_and_expiry(client, png_rgba):
    fid = upload(client, png_rgba).json()["id"]
    url = convert(client, [fid], target="jpg")["outputs"][0]["download_url"]
    q = parse_qs(urlparse(url).query)
    base = urlparse(url).path
    tampered = f"{base}?exp={int(q['exp'][0]) + 3600}&sig={q['sig'][0]}"
    assert client.get(tampered).status_code == 403
    assert client.get(f"{base}?exp={q['exp'][0]}&sig=AAAA").status_code == 403
    signer = client.app.state.signer
    past = int(time.time()) - 1
    assert client.get(f"{base}?exp={past}&sig={signer.sign(base.rsplit('/', 1)[1], past)}").status_code == 403
    assert client.get(url).status_code == 200


def test_upload_limits(tmp_path, registry):
    with make_client(tmp_path, registry, max_upload_bytes=1000) as c:
        r = upload(c, b"x" * 2000)
        assert r.status_code == 413 and r.json()["error_code"] == "input_too_large"
        assert upload(c, b"").status_code == 400
        assert not any((tmp_path / "data" / "uploads").rglob("*.*"))


def test_rate_limit(tmp_path, registry):
    with make_client(tmp_path, registry, uploads_per_minute=3) as c:
        codes = [upload(c, b"abc").status_code for _ in range(5)]
        assert codes == [201, 201, 201, 429, 429]


def test_bearer_token_mode(tmp_path, registry, png_rgba):
    with make_client(tmp_path, registry, auth_token="t0ken-xyz") as c:
        assert c.get("/api/v1/jobs").status_code == 401
        assert c.get("/api/v1/jobs", headers={"Authorization": "Bearer wrong"}).status_code == 401
        auth = {"Authorization": "Bearer t0ken-xyz"}
        assert c.get("/api/v1/jobs", headers=auth).status_code == 200
        assert c.get("/api/v1/health").status_code == 200  # health stays public


def test_hostile_upload_name(client, png_rgba):
    f = upload(client, png_rgba, "..%2F..%2Fetc%2Fpasswd%3Brm -rf.png").json()
    assert "/" not in f["name"] and ";" not in f["name"]
    job = convert(client, [f["id"]], target="jpg")
    assert job["outputs"][0]["name"] == "passwd_rm -rf.jpg"


def test_passwords_never_echoed(client, pdf3):
    fid = upload(client, pdf3, "a.pdf").json()["id"]
    job = convert(client, [fid], operation="protect", password="Sup3rSecret")
    assert job["status"] == "completed"
    everything = json.dumps(client.get("/api/v1/jobs").json())
    assert "Sup3rSecret" not in everything and job["options"]["password"] == "***"
    row = client.app.state.store.get_job(job["id"])
    assert "Sup3rSecret" not in row["options_json"]  # wiped from the DB after the job


# ------------------------------------------------------------------ lifecycle
def test_janitor_purges_expired(client, png_rgba):
    fid = upload(client, png_rgba).json()["id"]
    job = convert(client, [fid], target="jpg")
    res = client.app.state.janitor.sweep(now=time.time() + 7200)
    assert res["files"] == 2 and res["jobs"] == 1
    assert client.get(job["outputs"][0]["download_url"]).status_code == 404
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["status"] == "expired"
    data = Path(client.app.state.settings.data_dir)
    assert not [p for p in (data / "uploads").rglob("*") if p.is_file()]
    assert not [p for p in (data / "outputs").rglob("*") if p.is_file()]


def test_janitor_sweeps_orphaned_scratch(client):
    """A killed process cannot run the runner's cleanup: orphaned per-job scratch folders (working
    copies of user files) are removed once older than any live task could be."""
    scratch = Path(client.app.state.settings.data_dir) / "scratch"
    orphan = scratch / "oc-deadbeef-x"
    (orphan / "in").mkdir(parents=True)
    (orphan / "in" / "input.bin").write_bytes(b"user data")
    assert client.app.state.janitor.sweep()["scratch"] == 0          # recent: may belong to a live task
    assert orphan.exists()
    assert client.app.state.janitor.sweep(now=time.time() + 7 * 3600)["scratch"] == 1
    assert not orphan.exists()


def test_desktop_startup_clears_leftover_scratch(tmp_path, registry):
    left = tmp_path / "scratch" / "oc-deadbeef-y"
    left.mkdir(parents=True)
    (left / "copy-of-user-file").write_bytes(b"x")
    settings = Settings(data_dir=tmp_path, desktop=True, auth_token="t" * 32, run_workers=False)
    create_app(settings, registry)
    assert not left.exists() and (tmp_path / "scratch").is_dir()


def test_cancel_queued_job(tmp_path, registry, png_rgba):
    with make_client(tmp_path, registry) as c:
        c.app.state.pool.stop()  # no workers: job stays queued
        fid = upload(c, png_rgba).json()["id"]
        jid = c.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "jpg"},
                     headers=H).json()["id"]
        r = c.post(f"/api/v1/jobs/{jid}/cancel", headers=H)
        assert r.json()["status"] == "cancelled"
        assert c.post(f"/api/v1/jobs/{jid}/cancel", headers=H).status_code == 409


def test_restart_requeues_interrupted_jobs(tmp_path, registry, png_rgba):
    with make_client(tmp_path, registry) as c:
        fid = upload(c, png_rgba).json()["id"]
        cookies = dict(c.cookies)
        c.app.state.pool.stop()
        jid = c.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "png"},
                     headers=H).json()["id"]
        c.app.state.store.update_job(jid, status="running")  # simulate a crash mid-job
    with make_client(tmp_path, registry) as c2:              # same data dir = restart
        c2.cookies.update(cookies)
        assert wait(c2, jid)["status"] == "completed"


def test_spa_served_when_built(tmp_path, registry):
    static = tmp_path / "dist"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<!doctype html><title>OpenConvert</title>")
    (static / "assets" / "app.js").write_text("console.log(1)")
    with make_client(tmp_path, registry, static_dir=static) as c:
        assert "OpenConvert" in c.get("/").text
        assert "OpenConvert" in c.get("/history").text          # client-side route falls back to index
        assert "immutable" in c.get("/assets/app.js").headers["cache-control"]
        assert c.get("/api/v1/nope").status_code == 404
        # The HMAC key lives next to dist/ (data dir); traversal attempts must never return it.
        (static.parent / "secret.key").write_bytes(b"TOP-SECRET-KEY")
        for probe in ("/../secret.key", "/%2e%2e/secret.key", "/..%2fsecret.key", "/assets/..%2f..%2fsecret.key",
                      "/%2e%2e%5csecret.key"):
            assert b"TOP-SECRET-KEY" not in c.get(probe).content, probe


def test_desktop_mode_host_guard_and_token(tmp_path, registry, png_rgba):
    """Desktop sidecar: per-launch token + Host allow-list (blocks DNS rebinding from websites)."""
    with make_client(tmp_path, registry, auth_token="launch-token", desktop=True,
                     allowed_hosts="testserver,127.0.0.1:43210") as c:
        auth = {"Authorization": "Bearer launch-token"}
        assert c.get("/api/v1/health").status_code == 200
        assert c.get("/api/v1/config", headers=auth).json()["mode"] == "desktop"
        rebinding = c.get("/api/v1/jobs", headers={**auth, "Host": "evil.example:43210"})
        assert rebinding.status_code == 421 and rebinding.json()["error_code"] == "bad_host"
        assert c.get("/", headers={"Host": "attacker.test"}).status_code == 421   # even the UI page
        assert c.get("/api/v1/jobs", headers={**auth, "Host": "127.0.0.1:43210"}).status_code == 200
        assert c.get("/api/v1/jobs").status_code == 401                          # token still required
        f = c.post("/api/v1/files", content=png_rgba.read_bytes(),
                   headers={**auth, **H, "X-Filename": "a.png"}).json()
        jid = c.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [f["id"]], "target": "jpg"},
                     headers={**auth, **H}).json()["id"]
        for _ in range(300):
            job = c.get(f"/api/v1/jobs/{jid}", headers=auth).json()
            if job["status"] == "completed":
                break
            time.sleep(0.1)
        assert job["status"] == "completed"
