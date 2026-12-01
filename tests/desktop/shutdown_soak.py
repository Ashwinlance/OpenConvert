"""Repeated start/stop test of the INSTALLED desktop app (Windows).

    python tests/desktop/shutdown_soak.py <path-to-openconvert.exe> --data-dir <app data> [--cycles 30]

Each cycle starts the app, waits for its local server, then ends it one of three ways:
  close     - normal window close (WM_CLOSE), as the user's X button does
  kill      - the shell process is killed hard (crash, Task Manager "End task")
  kill-busy - killed hard while a video conversion is running (sidecar worker + FFmpeg alive)
and measures how long until NO process from the install folder is left. After every kill-busy
cycle the next start must find the scratch folder empty (startup cleanup of killed jobs).
Any process left after 15 s, or scratch not cleaned, is a failure. Exit code 0 = all passed.
Run it from a normal user session (e.g. via Explorer), not inside a virtualised app container.
"""
from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desktop_check as dc  # noqa: E402  (same folder: shared process helpers)


def busy_job(base: str, auth: dict, video: bytes) -> str:
    with httpx.Client(base_url=base, timeout=60) as c:
        fid = c.post("/api/v1/files", content=video, headers={**auth, "X-Filename": "soak.mp4"}).json()["id"]
        job = c.post("/api/v1/jobs", json={"operation": "convert", "file_ids": [fid], "target": "mkv",
                                           "options": {"video_codec": "h265", "preset": "slow"}}, headers=auth).json()
        for _ in range(100):
            st = c.get(f"/api/v1/jobs/{job['id']}", headers=auth).json()["status"]
            ffmpeg_running = any(p for p in dc.our_pids()) and "ffmpeg" in dc.describe(dc.our_pids()).lower()
            if st == "running" and ffmpeg_running:
                return "running (ffmpeg alive)"
            if st in ("completed", "failed"):
                return f"finished too early ({st})"
            time.sleep(0.2)
    return "not running"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("exe", type=Path)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--cycles", type=int, default=30)
    a = ap.parse_args()
    dc.INSTALL_DIR = a.exe.resolve().parent
    if dc.our_pids():
        print(f"precondition failed: OpenConvert already running ({dc.describe(dc.our_pids())})")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="ocsoak-"))
    hs = tmp / "handshake.json"
    import imageio_ffmpeg  # dev helper only: makes a 12 s 720p test video
    src = tmp / "soak.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "testsrc2=size=1280x720:rate=30:duration=12", "-pix_fmt", "yuv420p", str(src)], check=True)
    video = src.read_bytes()
    modes = ["close", "kill", "kill-busy"]
    rows, failures, killed_scratch = [], 0, set()
    for i in range(a.cycles):
        mode = modes[i % len(modes)]
        app = dc.launch(a.exe, hs)
        info = dc.handshake(hs)
        base, auth = f"http://127.0.0.1:{info['port']}", {"Authorization": f"Bearer {info['token']}", "X-OpenConvert-Request": "1"}
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                if httpx.get(base + "/api/v1/health", timeout=2).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        note = ""
        if killed_scratch:  # the folders of the job killed in the previous cycle must be gone after this start
            now = {p.name for p in (a.data_dir / "scratch").iterdir()} if (a.data_dir / "scratch").exists() else set()
            orphans = killed_scratch & now
            note = f"killed job's scratch {sorted(killed_scratch)}: {'still present FAIL' if orphans else 'removed'}"
            if now - killed_scratch:
                note += f"; new scratch {sorted(now - killed_scratch)} (interrupted job re-run by restart recovery)"
            failures += 1 if orphans else 0
            killed_scratch = set()
        nprocs = len(dc.our_pids())
        if mode == "kill-busy":
            note = (note + "; " if note else "") + "job " + busy_job(base, auth, video)
            nprocs = len(dc.our_pids())
        if mode == "close":
            subprocess.run(["taskkill", "/PID", str(app.pid)], capture_output=True)  # WM_CLOSE
        else:
            subprocess.run(["taskkill", "/PID", str(app.pid), "/F"], capture_output=True)
        left, took, desc = dc.wait_gone(15)
        ok = not left
        failures += 0 if ok else 1
        if mode == "kill-busy":  # what the killed run left behind
            killed_scratch = {p.name for p in (a.data_dir / "scratch").iterdir()} if (a.data_dir / "scratch").exists() else set()
        rows.append((i + 1, mode, nprocs, took, ok, note + (f"; lingering: {desc}" if desc else "")))
        print(f"cycle {i + 1:2} {mode:9} procs={nprocs} exit={'%.2fs' % took if took is not None else '>90s'} "
              f"{'PASS' if ok else 'FAIL'} {rows[-1][5]}", flush=True)
        app.wait(timeout=10)
    # one last start so the final kill-busy cycle's cleanup is checked too
    if killed_scratch:
        app = dc.launch(a.exe, hs)
        dc.handshake(hs)
        time.sleep(3)
        now = {p.name for p in (a.data_dir / "scratch").iterdir()} if (a.data_dir / "scratch").exists() else set()
        orphans = killed_scratch & now
        print(f"final start: killed job's scratch {sorted(killed_scratch)} {'still present FAIL' if orphans else 'removed PASS'}")
        failures += 1 if orphans else 0
        subprocess.run(["taskkill", "/PID", str(app.pid)], capture_output=True)
        dc.wait_gone(15)
    times = [r[3] for r in rows if r[3] is not None]
    for mode in modes:
        t = [r[3] for r in rows if r[1] == mode and r[3] is not None]
        if t:
            print(f"{mode:9}: n={len(t)} median={statistics.median(t):.2f}s max={max(t):.2f}s")
    print(f"\n{len(rows)} cycles, slowest exit {max(times):.2f}s, {failures} failure(s)")
    print("ALL PASSED" if not failures else f"{failures} FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
