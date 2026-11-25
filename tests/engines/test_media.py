"""Real-engine tests for FFmpeg (needs FFmpeg >= 6)."""
from __future__ import annotations

import pytest

from openconvert import errors as E
from openconvert.runner import Request, State

pytestmark = pytest.mark.ffmpeg


def ok(job):
    assert job.state == State.COMPLETED, (job.error_code, job.error)
    return job.outputs[0]


@pytest.mark.parametrize("target,options,vcodec", [
    ("webm", {"preset": "veryfast"}, "vp9"),
    ("mkv", {"video_codec": "h265", "preset": "ultrafast"}, "hevc"),
    ("mov", {"preset": "veryfast"}, "h264"),
    ("avi", {}, "mpeg4"),
    ("mp4", {"max_height": 240, "fps": 15, "preset": "veryfast"}, "h264"),
])
def test_video_conversions(run, video, target, options, vcodec):
    out = ok(run("convert", video, target, **options))
    assert abs(out.observed["duration"] - 4.0) < 0.3
    assert f"Video:{vcodec}" in out.observed["streams"]
    assert any(s.startswith("Audio:") for s in out.observed["streams"])


@pytest.mark.parametrize("target,codec", [
    ("mp3", "mp3"), ("wav", "pcm_s16le"), ("flac", "flac"), ("ogg", "vorbis"),
    ("opus", "opus"), ("m4a", "aac"), ("aac", "aac"),
])
def test_extract_audio(run, video, target, codec):
    out = ok(run("convert", video, target))
    assert out.observed["streams"] == [f"Audio:{codec}"]
    assert abs(out.observed["duration"] - 4.0) < 0.3


def test_audio_options(run, wav):
    out = ok(run("convert", wav, "mp3", audio_bitrate_kbps=64, sample_rate=22050, channels=1, normalize=True))
    assert out.observed["streams"] == ["Audio:mp3"]


def test_trim_exact_duration(run, video):
    out = ok(run("trim", video, None, start=1.0, end=2.5))
    assert out.fmt == "mp4" and abs(out.observed["duration"] - 1.5) < 0.2


def test_video_compress_is_smaller(run, video):
    out = ok(run("compress", video, None, crf=35, max_height=240, preset="veryfast"))
    assert out.size < video.stat().st_size


def test_gif(run, video):
    out = ok(run("convert", video, "gif", fps=8, width=160))
    assert out.observed["streams"] == ["Video:gif"]


def test_no_audio_track_is_explained(run, silent_video):
    job = run("convert", silent_video, "mp3")
    assert job.state == State.FAILED and job.error_code == E.FORMAT_MISMATCH


def test_silent_video_converts_without_audio(run, silent_video):
    out = ok(run("convert", silent_video, "webm", preset="veryfast"))
    assert out.observed["streams"] == ["Video:vp9"]


def test_corrupt_input_fails_cleanly(run, video, tmp_path):
    bad = tmp_path / "broken.mp4"
    bad.write_bytes(video.read_bytes()[:3000])
    job = run("convert", bad, "mp3")
    assert job.state in (State.FAILED, State.REJECTED)
    assert job.error_code in (E.INPUT_CORRUPT, E.ENGINE_FAILED, E.FORMAT_MISMATCH)
    assert not job.outputs


def test_progress_is_real_and_monotonic(runner, video, tmp_path):
    seen = []
    job = runner.run(Request("convert", [video], "webm", {"preset": "veryfast"}), tmp_path / "o",
                     lambda j: seen.append(j.progress))
    assert job.state == State.COMPLETED
    assert seen == sorted(seen) and seen[-1] == 1.0
    assert any(0 < p < 1 for p in seen), "FFmpeg -progress values should appear between 0 and 1"


def test_codec_container_mismatch_rejected(run, video):
    job = run("convert", video, "webm", video_codec="h264")
    assert job.error_code == E.INVALID_OPTIONS
