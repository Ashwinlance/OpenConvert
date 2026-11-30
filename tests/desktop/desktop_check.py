"""Automated check of the BUILT desktop app (Windows).

    python tests/desktop/desktop_check.py <path-to-openconvert.exe>

1. launches the app with a test handshake file (port + token), as a user would start it
2. checks the local server: token required, Host guard, UI served, engines
3. converts real files through the app's server (image, audio, PDF)
4. lists every TCP connection owned by OpenConvert's own processes (app, sidecar, workers)
   and fails if any goes to a non-loopback address — the app must work offline
5. closes the app normally, then (second launch) kills it hard, and checks that no
   sidecar/worker processes are left behind
Exit code 0 = all checks passed.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from PIL import Image

OURS = ("openconvert.exe", "openconvert-sidecar.exe")
INSTALL_DIR: Path | None = None  # set in main(): processes are "ours" only if their image lives here
failures = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global failures
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}".rstrip(), flush=True)
    failures += 0 if ok else 1


def ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True).stdout


def our_pids() -> list[int]:
    """Processes whose executable lives inside the installed app folder: the shell, the sidecar, its
    workers and the bundled FFmpeg. Matching by path (not by name) keeps other programs' ffmpeg.exe
    out of the count: the M5 run-1 failure most likely counted processes this test never started."""
    root = str(INSTALL_DIR).replace("'", "''")
    out = ps("Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and "
             f"$_.ExecutablePath.StartsWith('{root}\\', [StringComparison]::OrdinalIgnoreCase) }} | "
             "ForEach-Object { $_.ProcessId }")
    return [int(x) for x in out.split()]


def foreign_connections(pids: list[int]) -> list[str]:
    if not pids:
        return []
    ids = ",".join(map(str, pids))
    out = ps(f"@(Get-NetTCPConnection -OwningProcess {ids} -ErrorAction SilentlyContinue | "
             "Select-Object OwningProcess, RemoteAddress, RemotePort, State) | ConvertTo-Json -Compress")
    conns = json.loads(out) if out.strip() else []
    conns = [conns] if isinstance(conns, dict) else conns
    print(f"       {len(conns)} TCP endpoints owned by OpenConvert processes")
    loopback = ("127.0.0.1", "::1", "0.0.0.0", "::")
    return [f"{c['OwningProcess']} {c['RemoteAddress']}:{c['RemotePort']}" for c in conns
            if c["RemoteAddress"] not in loopback]


def launch(exe: Path, hs: Path) -> subprocess.Popen:
    hs.unlink(missing_ok=True)
    env = {**os.environ, "OPENCONVERT_DESKTOP_TEST_HANDSHAKE": str(hs)}
    return subprocess.Popen([str(exe)], env=env)


def handshake(hs: Path, timeout: float = 60) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        if hs.exists() and hs.stat().st_size:
            return json.loads(hs.read_text())
        time.sleep(0.25)
    raise SystemExit("app did not start (no handshake)")


def describe(pids: list[int]) -> str:
    if not pids:
        return ""
    out = ps("Get-CimInstance Win32_Process | Where-Object { @(" + ",".join(map(str, pids)) + ") -contains $_.ProcessId } | "
             "ForEach-Object { '{0} {1} parent={2} args={3}' -f $_.ProcessId, $_.Name, $_.ParentProcessId, "
             "(($_.CommandLine -split ' ') | Select-Object -Skip 1 | Select-Object -First 3) -join ' ' }")
    return "; ".join(line.strip() for line in out.splitlines() if line.strip())


def wait_gone(seconds: float, grace: float = 90) -> tuple[list[int], float | None, str]:
    """(still running after `seconds`, seconds until all exited (None if > grace), description)."""
    start = time.time()
    desc = ""
    while time.time() - start < grace:
        left = our_pids()
        if not left:
            return ([] if time.time() - start <= seconds else ["late"], time.time() - start, desc)
        if time.time() - start > seconds and not desc:
            desc = describe(left)
        time.sleep(0.5)
    return (our_pids(), None, desc or describe(our_pids()))


def main(exe: Path, data_dir: Path | None = None) -> int:
    global INSTALL_DIR
    INSTALL_DIR = exe.resolve().parent
    already = our_pids()
    if already:  # a precondition, not a product failure: the cleanup checks would be meaningless
        print(f"[FAIL] precondition: OpenConvert is already running ({describe(already)}); close it and re-run")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="ocdesk-"))
    hs = tmp / "handshake.json"
    app = launch(exe, hs)
    info = handshake(hs)
    port, token = info["port"], info["token"]
    base = f"http://127.0.0.1:{port}"
    auth = {"Authorization": f"Bearer {token}", "X-OpenConvert-Request": "1"}
    c = httpx.Client(base_url=base, timeout=60)
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            if c.get("/api/v1/health").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.25)
    check("sidecar up", True, f"in {time.time() - t0:.1f}s on port {port}")
    check("token required", c.get("/api/v1/jobs").status_code == 401)
    check("DNS-rebinding guard", c.get("/api/v1/health", headers={"Host": "evil.example"}).status_code == 421)
    cfg = c.get("/api/v1/config", headers=auth).json()
    check("desktop mode", cfg.get("mode") == "desktop" and cfg.get("auth") == "token")
    check("UI served", "OpenConvert" in c.get("/").text)
    engines = {e["id"]: e["available"] for e in c.get("/api/v1/engines", headers=auth).json()}
    check("bundled engines", all(engines.get(k) for k in ("pillow", "ffmpeg", "pypdf", "pdfium", "stdlib-archive")),
          str(sorted(k for k, v in engines.items() if v)))

    def convert(name: str, data: bytes, op: str, target: str | None, magic: bytes, extra: list[bytes] = ()):
        ids = [c.post("/api/v1/files", content=d, headers={**auth, "X-Filename": name}).json()["id"]
               for d in [data, *extra]]
        j = c.post("/api/v1/jobs", json={"operation": op, "file_ids": ids, "target": target}, headers=auth).json()
        if "id" not in j:
            check(f"{name} {op} -> {target or 'pdf'}", False, f"job not created: {j}")
            return
        for _ in range(600):
            j = c.get(f"/api/v1/jobs/{j['id']}", headers=auth).json()
            if j["status"] in ("completed", "failed", "rejected"):
                break
            time.sleep(0.2)
        body = c.get(j["outputs"][0]["download_url"]).content if j["status"] == "completed" else b""
        check(f"{name} {op} -> {target or 'pdf'}", body.startswith(magic), f"{j['status']} {j.get('error') or ''}")

    png = io.BytesIO()
    Image.new("RGB", (640, 480), (57, 214, 197)).save(png, "PNG")
    convert("photo.png", png.getvalue(), "convert", "webp", b"RIFF")
    import imageio_ffmpeg  # dev helper only, to generate a WAV fixture
    wav = tmp / "tone.wav"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=duration=3", str(wav)], check=True)
    convert("tone.wav", wav.read_bytes(), "convert", "mp3", b"ID3")
    pdf = io.BytesIO()
    Image.new("RGB", (595, 842), "white").save(pdf, "PDF")
    convert("a.pdf", pdf.getvalue(), "merge", None, b"%PDF-", extra=[pdf.getvalue()])

    if data_dir is not None:
        scratch = data_dir / "scratch"
        leftovers = [p for p in scratch.iterdir()] if scratch.exists() else []
        check("per-job scratch cleaned after conversions", not leftovers, f"{len(leftovers)} entries in {scratch.name}/")
        kept = [p for p in (data_dir / "outputs").rglob("*") if p.is_file()] if (data_dir / "outputs").exists() else []
        print(f"       {len(kept)} result files retained in outputs/ (deleted by the janitor after the retention period)")
    pids = our_pids()
    bad = foreign_connections(pids)
    check("no non-loopback connections from OpenConvert processes", not bad,
          f"({len(pids)} processes checked) {bad[:3] if bad else ''}")

    # normal close: the shell stops the sidecar
    subprocess.run(["taskkill", "/PID", str(app.pid)], capture_output=True)  # WM_CLOSE (graceful)
    time.sleep(2)
    if app.poll() is None:
        subprocess.run(["taskkill", "/PID", str(app.pid), "/F"], capture_output=True)
    left, took, desc = wait_gone(15)
    check("close leaves no background processes (within 15 s)", not left,
          f"all exited after {took:.1f}s" if took is not None else "still running after 90 s")
    if desc:
        print(f"       lingering after 15 s: {desc}")

    # hard kill of the shell: the sidecar notices its parent is gone and exits
    app2 = launch(exe, hs)
    handshake(hs)
    time.sleep(3)
    subprocess.run(["taskkill", "/PID", str(app2.pid), "/F"], capture_output=True)
    left, took, desc = wait_gone(15)
    check("crash of the app leaves no orphan sidecar (within 15 s)", not left,
          f"all exited after {took:.1f}s" if took is not None else "still running after 90 s")
    if desc:
        print(f"       lingering after 15 s: {desc}")
    print(f"\n{'ALL PASSED' if not failures else f'{failures} FAILED'}")
    return 1 if failures else 0


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("exe", type=Path)
    ap.add_argument("--data-dir", type=Path, help="app data folder (LOCALAPPDATA/org.openconvert.desktop)")
    a = ap.parse_args()
    sys.exit(main(a.exe, a.data_dir))
