"""Security tests: hostile files, hostile names, resource exhaustion, sandbox behaviour."""
from __future__ import annotations

import io
import sys
import tarfile
import threading
import time
import zipfile
from pathlib import Path

import pytest
from openconvert import errors as E
from openconvert.engines.base import RunContext, run_python_worker
from openconvert.policy import Policy
from openconvert.runner import Request, Runner, State
from openconvert.sandbox import Limits
from openconvert.sandbox import run as sandbox_run
from PIL import Image


def failed(job, *codes):
    assert job.state in (State.FAILED, State.REJECTED), job.state
    assert job.error_code in codes, (job.error_code, job.error)
    assert not job.outputs


# ------------------------------------------------------------------ archives
def test_zip_path_traversal_rejected(run, tmp_path):
    z = tmp_path / "evil.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("ok.txt", "fine")
        zf.writestr("../../escape.txt", "pwned")
    for op, tgt in (("extract", "directory"), ("convert", "tar")):
        failed(run(op, z, tgt), E.UNSAFE_ARCHIVE)
    assert not (tmp_path / "escape.txt").exists() and not (tmp_path.parent / "escape.txt").exists()


@pytest.mark.parametrize("name", ["/etc/passwd", "C:/Windows/x.dll", "a/../../b"])
def test_absolute_and_drive_names_rejected(run, tmp_path, name):
    z = tmp_path / "abs.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr(name, "x")
    failed(run("extract", z, "directory"), E.UNSAFE_ARCHIVE)


def test_tar_symlink_rejected(run, tmp_path):
    t = tmp_path / "link.tar"
    with tarfile.open(t, "w") as tf:
        ti = tarfile.TarInfo("innocent")
        ti.type, ti.linkname = tarfile.SYMTYPE, "/etc/passwd"
        tf.addfile(ti)
    failed(run("extract", t, "directory"), E.UNSAFE_ARCHIVE)


def test_zip_symlink_rejected(run, tmp_path):
    z = tmp_path / "zlink.zip"
    with zipfile.ZipFile(z, "w") as zf:
        info = zipfile.ZipInfo("link")
        info.external_attr = (0o120777 << 16)
        zf.writestr(info, "/etc/passwd")
    failed(run("extract", z, "directory"), E.UNSAFE_ARCHIVE)


def test_zip_bomb_ratio_rejected(run, tmp_path):
    z = tmp_path / "bomb.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        with zf.open("zeros.bin", "w") as fh:
            block = b"\0" * (1 << 20)
            for _ in range(80):  # 80 MiB of zeros -> ~80 KiB compressed (~1000x)
                fh.write(block)
    assert z.stat().st_size < 200_000
    failed(run("extract", z, "directory"), E.UNSAFE_ARCHIVE)


def test_too_many_members(registry, tmp_path):
    z = tmp_path / "many.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for i in range(60):
            zf.writestr(f"f{i}.txt", "x")
    r = Runner(registry, Policy(archive_max_members=50))
    failed(r.run(Request("extract", [z], "directory"), tmp_path / "o"), E.UNSAFE_ARCHIVE)


def test_tgz_total_size_enforced_while_streaming(registry, tmp_path):
    t = tmp_path / "big.tar.gz"
    with tarfile.open(t, "w:gz") as tf:
        data = b"\0" * (3 * 1024 * 1024)
        ti = tarfile.TarInfo("z.bin")
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    r = Runner(registry, Policy(archive_max_total_bytes=1024 * 1024))
    failed(r.run(Request("convert", [t], "zip"), tmp_path / "o"), E.UNSAFE_ARCHIVE)


# ------------------------------------------------------------------ inputs
def test_unknown_content_rejected(run, tmp_path):
    p = tmp_path / "playlist.m3u8"
    p.write_text("#EXTM3U\n#EXTINF:1,\nhttp://169.254.169.254/latest/meta-data\n")
    # A playlist is plain text: it can never be routed to FFmpeg, whatever engines are installed.
    job = run("convert", p, "mp4")
    failed(job, E.UNSUPPORTED_FORMAT, E.FORMAT_MISMATCH, E.UNSUPPORTED_PAIR)
    assert job.engine != "ffmpeg"


def test_disguised_file_judged_by_content(run, png_rgba, tmp_path):
    fake = tmp_path / "report.pdf"
    fake.write_bytes(png_rgba.read_bytes())
    failed(run("rotate", fake), E.FORMAT_MISMATCH)
    job = run("convert", fake, "jpg")   # but it IS a valid PNG, so converting it works
    assert job.state == State.COMPLETED and job.inputs[0].detected == "png"


HOSTILE = ["a;rm -rf ~.png", "$(touch pwned).png", "..\\..\\x.png", "../../../etc/x.png", "`id`|x.png",
           "CON.png", "x\x00.png", "a\nb.png"]


@pytest.mark.parametrize("name", HOSTILE)
@pytest.mark.parametrize("op,target", [("convert", "webp"), ("archive", "zip")])
def test_hostile_upload_names_are_inert(runner, png_rgba, tmp_path, name, op, target):
    """Uploaded names are untrusted metadata: they may only become sanitised output/member names."""
    out_dir = tmp_path / "out"
    job = runner.run(Request(op, [png_rgba], target, {}, display_names=[name]), out_dir)
    assert job.state == State.COMPLETED, job.error
    out = job.outputs[0].path
    assert out.parent == out_dir
    assert not any(c in out.name for c in ";$`|\\/\x00\n")
    assert not (tmp_path / "pwned").exists()
    if op == "archive":
        with zipfile.ZipFile(out) as zf:
            (member,) = zf.namelist()
        assert "/" not in member and ".." not in member and not any(c in member for c in ";$`|\\\x00\n")


def test_real_file_with_shell_chars_in_name(run, png_rgba, tmp_path):
    src = tmp_path / "in" / "a;rm -rf $(id).png"
    src.parent.mkdir()
    src.write_bytes(png_rgba.read_bytes())
    job = run("convert", src, "webp")
    assert job.state == State.COMPLETED and job.outputs[0].path.name == "a_rm -rf _id.webp"


def test_input_size_limit(registry, png_rgba, tmp_path):
    r = Runner(registry, Policy(max_input_bytes=1000))
    failed(r.run(Request("convert", [png_rgba], "jpg"), tmp_path / "o"), E.INPUT_TOO_LARGE)


def test_pixel_bomb_rejected(registry, tmp_path):
    p = tmp_path / "huge.png"
    Image.new("1", (12000, 12000)).save(p)  # tiny file, 144 MP
    assert p.stat().st_size < 1_000_000
    r = Runner(registry, Policy(max_image_pixels=50_000_000))
    failed(r.run(Request("convert", [p], "jpg"), tmp_path / "o"), E.RESOURCE_LIMIT)


def test_corrupt_image(run, png_rgba, tmp_path):
    bad = tmp_path / "trunc.png"
    bad.write_bytes(png_rgba.read_bytes()[:200])
    failed(run("convert", bad, "jpg"), E.INPUT_CORRUPT, E.ENGINE_FAILED)


def test_option_injection_rejected(run, png_rgba):
    failed(run("convert", png_rgba, "jpg", quality="90 -f lavfi"), E.INVALID_OPTIONS)
    failed(run("convert", png_rgba, "jpg", background="#fff; rm"), E.INVALID_OPTIONS)


def test_cancel_before_start(runner, png_rgba, tmp_path):
    job = runner.submit(Request("convert", [png_rgba], "jpg"))
    job.cancel.set()
    runner.execute_job(job, tmp_path / "o")
    assert job.state == State.CANCELLED


def test_scratch_is_cleaned(runner, png_rgba, tmp_path, run):
    run("convert", png_rgba, "jpg")
    run("convert", png_rgba, "docx")  # rejected job must clean up too
    assert list(runner.scratch_root.iterdir()) == []


# ------------------------------------------------------------------ sandbox
PY = sys.executable


def test_sandbox_timeout_kills(tmp_path):
    t0 = time.monotonic()
    res = sandbox_run([PY, "-c", "import time; time.sleep(30)"], cwd=tmp_path, limits=Limits(timeout_s=1))
    assert res.timed_out and time.monotonic() - t0 < 10


def test_sandbox_kills_grandchildren(tmp_path):
    marker = (tmp_path / "survivor").as_posix()
    child = f"import time; time.sleep(3); open({marker!r}, 'w').write('x')"
    code = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(30)"
    res = sandbox_run([PY, "-c", code], cwd=tmp_path, limits=Limits(timeout_s=1))
    assert res.timed_out
    time.sleep(4)
    assert not Path(marker).exists(), "child process outlived the sandbox"


@pytest.mark.xfail(sys.platform == "darwin", strict=True,
                   reason="KNOWN LIMITATION KI-016: macOS does not enforce RLIMIT_AS, so the sandbox cannot cap engine "
                          "memory there (first seen in hosted CI run 46668223464). Strict: if macOS ever enforces it, "
                          "this XFAIL turns into a failure and the limitation entry must be updated.")
def test_sandbox_memory_limit(tmp_path):
    res = sandbox_run([PY, "-c", "x = bytearray(1500 * 1024 * 1024); print('allocated')"],
                      cwd=tmp_path, limits=Limits(timeout_s=60, memory_mb=256))
    assert res.returncode != 0 and "allocated" not in res.stdout
    assert res.memory_exceeded


def test_sandbox_cancel(tmp_path):
    ev = threading.Event()
    threading.Timer(0.5, ev.set).start()
    res = sandbox_run([PY, "-c", "import time; time.sleep(30)"], cwd=tmp_path, limits=Limits(timeout_s=60), cancel=ev)
    assert res.cancelled


def test_sandbox_rejects_shell_strings(tmp_path):
    with pytest.raises(TypeError):
        sandbox_run("echo hi", cwd=tmp_path, limits=Limits())  # type: ignore[arg-type]


def test_sandbox_env_is_minimal(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENCONVERT_SECRET_TOKEN", "do-not-leak")
    res = sandbox_run([PY, "-c", "import os; print(sorted(os.environ))"], cwd=tmp_path, limits=Limits())
    assert "OPENCONVERT_SECRET_TOKEN" not in res.stdout


def test_worker_never_imports_from_scratch(tmp_path, pdf3):
    """A planted module in the working dir must not shadow real imports (python -P)."""
    marker = tmp_path / "PWNED"
    for mod in ("openconvert", "pypdf", "json"):
        pkg = tmp_path / mod
        pkg.mkdir()
        (pkg / "__init__.py").write_text(f"open(r'{marker}', 'w').write('x')\n")
    ctx = RunContext(Policy(), tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    req = {"kind": "pdf", "action": "run", "engine": "pypdf", "operation": "rotate", "inputs": [str(pdf3)],
           "input_formats": ["pdf"], "input_names": ["three.pdf"], "target": "pdf",
           "options": {"angle": 90, "pages": "all"}, "out_dir": str(out), "out_stem": "r"}
    res = run_python_worker(req, ctx)
    assert res["outputs"] and not marker.exists()
