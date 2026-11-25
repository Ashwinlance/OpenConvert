"""Real-engine tests: Pillow, pypdf, stdlib archives. Every output is independently verified
by the runner; these tests additionally re-open outputs themselves."""
from __future__ import annotations

import tarfile
import zipfile

import pytest
from PIL import Image
from pypdf import PdfReader

from openconvert import errors as E
from openconvert.runner import State

IMAGE_TARGETS = ["jpg", "png", "webp", "gif", "bmp", "tiff", "ico", "avif"]


def ok(job):
    assert job.state == State.COMPLETED, (job.error_code, job.error)
    assert job.progress == 1.0
    return job.outputs


@pytest.mark.parametrize("target", IMAGE_TARGETS)
def test_png_to_every_raster_format(run, png_rgba, registry, target):
    if not any(c.engine == "pillow" and target in c.outputs for c in registry.capabilities):
        pytest.skip(f"{target} not supported by this Pillow build")
    out = ok(run("convert", png_rgba, target))[0]
    with Image.open(out.path) as im:
        assert im.format == {"jpg": "JPEG", "tiff": "TIFF"}.get(target, target.upper())
        if target != "ico":
            assert im.size == (640, 480)
        if target in ("jpg", "bmp"):
            assert im.mode == "RGB"  # alpha flattened onto background


def test_resize_keeps_aspect(run, png_rgba):
    out = ok(run("convert", png_rgba, "webp", width=320))[0]
    assert out.observed["size"] == [320, 240]


def test_resize_exact(run, png_rgba):
    out = ok(run("resize", png_rgba, None, width=100, height=100, fit="exact"))[0]
    assert out.fmt == "png" and out.observed["size"] == [100, 100]


def test_compress_reduces_size(run, jpg_exif):
    big = ok(run("convert", jpg_exif, "jpg", quality=100))[0]
    small = ok(run("compress", big.path, None, quality=30))[0]
    assert small.size < big.size


def test_exif_stripped_and_orientation_applied(run, jpg_exif):
    out = ok(run("convert", jpg_exif, "png"))[0]
    with Image.open(out.path) as im:
        assert im.size == (200, 300)          # orientation 6 applied: 300x200 -> 200x300
        assert not im.getexif()


def test_metadata_kept_when_asked(run, jpg_exif):
    out = ok(run("convert", jpg_exif, "jpg", strip_metadata=False, auto_orient=False))[0]
    with Image.open(out.path) as im:
        assert im.getexif().get(0x010F) == "OpenConvertTestCamera"


def test_animated_gif_to_webp_keeps_frames(run, gif_anim):
    out = ok(run("convert", gif_anim, "webp"))[0]
    assert out.observed["frames"] == 5


def test_images_to_pdf(run, png_rgba, jpg_exif):
    out = ok(run("images-to-pdf", [png_rgba, jpg_exif]))[0]
    assert len(PdfReader(out.path).pages) == 2


# ------------------------------------------------------------------ PDF
def test_merge(run, pdf3, pdf2):
    out = ok(run("merge", [pdf3, pdf2]))[0]
    assert out.path.name == "merged.pdf" and len(PdfReader(out.path).pages) == 5


def test_split_each_and_ranges(run, pdf3):
    outs = ok(run("split", pdf3))
    assert [len(PdfReader(o.path).pages) for o in outs] == [1, 1, 1]
    outs = ok(run("split", pdf3, None, mode="ranges", ranges="1-2;3"))
    assert [len(PdfReader(o.path).pages) for o in outs] == [2, 1]


def test_rotate_selected_pages(run, pdf3):
    out = ok(run("rotate", pdf3, None, angle=270, pages="2"))[0]
    assert [p.rotation for p in PdfReader(out.path).pages] == [0, 270, 0]


def test_extract_and_remove(run, pdf3):
    assert len(PdfReader(ok(run("extract-pages", pdf3, None, pages="1,3"))[0].path).pages) == 2
    assert len(PdfReader(ok(run("remove-pages", pdf3, None, pages="1"))[0].path).pages) == 2
    job = run("remove-pages", pdf3, None, pages="1-3")
    assert job.state == State.FAILED and job.error_code == E.INVALID_OPTIONS


def test_protect_unlock_roundtrip(run, pdf3):
    locked = ok(run("protect", pdf3, None, password="s3cret!"))[0]
    r = PdfReader(locked.path)
    assert r.is_encrypted
    blocked = run("rotate", locked.path)
    assert blocked.state == State.FAILED and blocked.error_code == E.PASSWORD_REQUIRED
    wrong = run("unlock", locked.path, None, password="nope")
    assert wrong.error_code == E.WRONG_PASSWORD
    unlock_job = run("unlock", locked.path, None, password="s3cret!")
    assert not PdfReader(ok(unlock_job)[0].path).is_encrypted
    assert "s3cret" not in str(blocked.summary()) + str(unlock_job.summary())


def test_missing_required_option(run, pdf3):
    job = run("extract-pages", pdf3)
    assert job.state == State.REJECTED and job.error_code == E.INVALID_OPTIONS


# ------------------------------------------------------------------ archives
def test_zip_to_tgz_and_back(run, zip_ok):
    tgz = ok(run("convert", zip_ok, "tgz"))[0]
    assert tgz.path.name.endswith(".tar.gz")
    with tarfile.open(tgz.path) as tf:
        assert sorted(m.name for m in tf.getmembers() if m.isreg()) == ["data/numbers.csv", "docs/readme.txt"]
    back = ok(run("convert", tgz.path, "zip"))[0]
    with zipfile.ZipFile(back.path) as zf:
        assert zf.read("docs/readme.txt") == b"hello OpenConvert\n" * 50


def test_tar_to_zip(run, tar_ok):
    out = ok(run("convert", tar_ok, "zip"))[0]
    with zipfile.ZipFile(out.path) as zf:
        assert zf.namelist() == ["a/b.txt"]


def test_extract(run, zip_ok):
    out = ok(run("extract", zip_ok, "directory"))[0]
    assert out.path.is_dir()
    assert (out.path / "docs" / "readme.txt").read_bytes().startswith(b"hello")


def test_pack_any_files_with_duplicate_names(run, png_rgba, pdf3, tmp_path):
    other = tmp_path / "x" / png_rgba.name
    other.parent.mkdir()
    other.write_bytes(png_rgba.read_bytes())
    out = ok(run("archive", [png_rgba, pdf3, other], "zip"))[0]
    with zipfile.ZipFile(out.path) as zf:
        assert sorted(zf.namelist()) == ["gradient-1.png", "gradient.png", "three.pdf"]


def test_batch_runs_concurrently(runner, png_rgba, tmp_path):
    from openconvert.runner import Request
    jobs = runner.run_batch([Request("convert", [png_rgba], t) for t in ("jpg", "webp", "png", "gif")], tmp_path / "b")
    assert all(j.state == State.COMPLETED for j in jobs)
    assert len({o.path for j in jobs for o in j.outputs}) == 4
