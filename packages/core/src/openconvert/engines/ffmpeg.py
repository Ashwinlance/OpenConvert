"""FFmpeg adapter: audio/video conversion, compression, trimming, GIF, audio extraction.

FFmpeg is invoked directly (it is already a separate process) through the sandbox
with argv lists. Network protocols are disabled for inputs, and every
user-controlled value reaches FFmpeg only as a validated enum/number.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from .. import errors as E
from ..errors import ConversionError
from ..options import schema
from ..sandbox import Limits, run
from .base import Adapter, Capability, EngineInfo, Output, RunContext, TaskSpec

MIN_MAJOR = 6  # ADR-007 / KI-001: 4.2.x produced broken HEVC/MKV timestamps

VIDEO = ("mp4", "mov", "mkv", "webm", "avi")
AUDIO = ("mp3", "wav", "flac", "ogg", "opus", "m4a", "aac")
VIDEO_OUT = VIDEO + ("gif",)

V_ENC = {"h264": "libx264", "h265": "libx265", "vp9": "libvpx-vp9", "av1": "libaom-av1", "mpeg4": "mpeg4"}
A_ENC = {"aac": "aac", "mp3": "libmp3lame", "opus": "libopus", "vorbis": "libvorbis", "flac": "flac",
         "pcm": "pcm_s16le"}
CONTAINER_V = {"mp4": ("h264", "h265", "av1", "mpeg4"), "mov": ("h264", "h265", "mpeg4"),
               "mkv": ("h264", "h265", "vp9", "av1", "mpeg4"), "webm": ("vp9", "av1"), "avi": ("mpeg4", "h264")}
CONTAINER_A = {"mp4": ("aac", "mp3", "opus"), "mov": ("aac", "mp3"), "mkv": ("aac", "mp3", "opus", "vorbis", "flac"),
               "webm": ("opus", "vorbis"), "avi": ("mp3", "aac")}
DEFAULT_V = {"mp4": "h264", "mov": "h264", "mkv": "h264", "webm": "vp9", "avi": "mpeg4"}
DEFAULT_A = {"mp4": "aac", "mov": "aac", "mkv": "aac", "webm": "opus", "avi": "mp3"}
AUDIO_TARGET = {"mp3": "mp3", "wav": "pcm", "flac": "flac", "ogg": "vorbis", "opus": "opus", "m4a": "aac", "aac": "aac"}
MUXER = {"mkv": "matroska", "tgz": None, "m4a": "ipod", "aac": "adts", "ogg": "ogg", "opus": "opus"}
LOSSLESS_AUDIO = {"wav", "flac"}

_TRIM = dict(
    start={"type": "number", "minimum": 0, "maximum": 86400, "default": 0, "description": "Start time (s)"},
    end={"type": "number", "minimum": 0, "maximum": 86400, "default": 0, "description": "End time (s), 0 = to end"},
)
_AUDIO_OPTS = dict(
    audio_bitrate_kbps={"type": "integer", "enum": [0, 32, 48, 64, 96, 128, 160, 192, 256, 320], "default": 0,
                        "description": "0 = encoder default"},
    sample_rate={"type": "integer", "enum": [0, 8000, 16000, 22050, 32000, 44100, 48000, 96000], "default": 0},
    channels={"type": "integer", "enum": [0, 1, 2], "default": 0, "description": "0 = keep"},
    normalize={"type": "boolean", "default": False, "description": "EBU R128 loudness normalisation (-16 LUFS)"},
)
_VIDEO_OPTS = dict(
    video_codec={"type": "string", "enum": ["auto", "h264", "h265", "vp9", "av1", "mpeg4"], "default": "auto"},
    crf={"type": "integer", "minimum": 0, "maximum": 51, "default": 23,
         "description": "Constant quality: lower = better/larger (x264 default 23)"},
    preset={"type": "string", "enum": ["ultrafast", "veryfast", "fast", "medium", "slow", "slower"],
            "default": "medium", "description": "Speed/efficiency trade-off (x264/x265)"},
    max_height={"type": "integer", "enum": [0, 2160, 1440, 1080, 720, 480, 360, 240], "default": 0,
                "description": "Downscale so height <= this (0 = keep)"},
    fps={"type": "integer", "minimum": 0, "maximum": 120, "default": 0, "description": "0 = keep"},
    audio_codec={"type": "string", "enum": ["auto", "aac", "mp3", "opus", "vorbis", "flac", "none"], "default": "auto"},
    audio_bitrate_kbps={"type": "integer", "enum": [0, 64, 96, 128, 160, 192, 256, 320], "default": 0},
)


def find_ffmpeg() -> str | None:
    for cand in (os.environ.get("OPENCONVERT_FFMPEG"), shutil.which("ffmpeg")):
        if cand and Path(cand).is_file():
            return cand
    try:
        import imageio_ffmpeg  # dev convenience only
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        return None


def parse_version(banner: str) -> tuple[str, int | None]:
    m = re.search(r"ffmpeg version (\S+)", banner)
    ver = m.group(1) if m else "unknown"
    mm = re.match(r"n?(\d+)\.", ver)
    if mm:
        return ver, int(mm.group(1))
    if re.match(r"N-\d+", ver) or ver.startswith("git"):
        return ver, 99  # development snapshot: newer than any release
    return ver, None


class FfmpegAdapter(Adapter):
    id = "ffmpeg"
    licence = "LGPL-2.1+ / GPL (build-dependent)"

    def __init__(self, exe: str | None = None):
        self.exe = exe

    def probe(self) -> EngineInfo:
        exe = self.exe or find_ffmpeg()
        if not exe:
            return EngineInfo(self.id, False, reason="ffmpeg not found (set OPENCONVERT_FFMPEG)", licence=self.licence)
        try:
            banner = subprocess.run([exe, "-hide_banner", "-version"], capture_output=True, text=True,  # noqa: S603
                                    timeout=20).stdout
            enc = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True,  # noqa: S603
                                 timeout=20).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return EngineInfo(self.id, False, reason=f"ffmpeg not runnable: {e}", licence=self.licence)
        ver, major = parse_version(banner)
        encoders = set(re.findall(r"^\s[VAS][\w.]{5}\s+(\S+)", enc, re.M))
        gpl = "--enable-gpl" in banner
        info = EngineInfo(self.id, True, ver, licence="GPL" if gpl else "LGPL-2.1+",
                          features={"exe": exe, "encoders": sorted(encoders), "gpl_build": gpl})
        if major is None or major < MIN_MAJOR:
            info.available = False
            info.reason = f"FFmpeg {ver} is older than {MIN_MAJOR}.0 (known defects, KI-001); install a current build"
        self.exe = exe
        return info

    def capabilities(self, info: EngineInfo) -> list[Capability]:
        enc = set(info.features.get("encoders", []))
        vcodecs = [c for c, e in V_ENC.items() if e in enc]
        vopts = dict(_VIDEO_OPTS)
        vopts["video_codec"] = {**vopts["video_codec"], "enum": ["auto", *vcodecs]}
        gif_opts = schema(fps={"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
                          width={"type": "integer", "minimum": 0, "maximum": 1920, "default": 480,
                                 "description": "0 = keep"}, **_TRIM)
        a_out = tuple(t for t in AUDIO if A_ENC[AUDIO_TARGET[t]] in enc)
        comp = dict(vopts, crf={**vopts["crf"], "default": 28},
                    audio_bitrate_kbps={**vopts["audio_bitrate_kbps"], "default": 96})
        return [
            Capability(self.id, "convert", VIDEO, VIDEO, schema(**vopts, **_TRIM), "Convert video containers/codecs"),
            Capability(self.id, "convert", VIDEO, ("gif",), gif_opts, "Video to animated GIF"),
            Capability(self.id, "convert", VIDEO + AUDIO, a_out, schema(**_AUDIO_OPTS, **_TRIM),
                       "Convert audio or extract the audio track"),
            Capability(self.id, "compress", VIDEO, ("same",), schema(**comp), "Re-encode video smaller"),
            Capability(self.id, "compress", tuple(a for a in a_out if a not in LOSSLESS_AUDIO), ("same",),
                       schema(**dict(_AUDIO_OPTS, audio_bitrate_kbps={**_AUDIO_OPTS["audio_bitrate_kbps"],
                                                                      "default": 96})),
                       "Re-encode audio at a lower bitrate"),
            Capability(self.id, "trim", VIDEO + AUDIO, ("same",), schema(**_TRIM), "Cut a time range (re-encodes)"),
        ]

    # --------------------------------------------------------------- execution
    def _duration(self, path: Path, ctx: RunContext) -> float | None:
        res = run([self.exe, "-hide_banner", "-nostdin", "-protocol_whitelist", "file", "-i", f"file:{path}"],
                  cwd=ctx.workdir, limits=Limits(60, 512, 1 << 20))
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", res.stderr)
        return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None

    def _streams(self, path: Path, ctx: RunContext) -> list[tuple[str, str]]:
        res = run([self.exe, "-hide_banner", "-nostdin", "-protocol_whitelist", "file", "-i", f"file:{path}"],
                  cwd=ctx.workdir, limits=Limits(60, 512, 1 << 20))
        return re.findall(r"Stream #\S+?(?:\[\w+\])?(?:\(\w+\))?: (Video|Audio): (\w+)", res.stderr)

    def build_argv(self, task: TaskSpec, src: Path, dst: Path, has_audio: bool, duration: float | None,
                   threads: int | None = None) -> tuple[list[str], float | None]:
        o, op, target = task.options, task.operation, task.target
        src_fmt = task.input_formats[0]
        if op in ("compress", "trim"):
            target = src_fmt
        start, end = float(o.get("start", 0) or 0), float(o.get("end", 0) or 0)
        if end and end <= start:
            raise ConversionError(E.INVALID_OPTIONS, "end must be greater than start")
        if duration is not None and start >= duration:
            raise ConversionError(E.INVALID_OPTIONS, f"start {start}s is beyond the duration {duration:.2f}s")
        argv = [self.exe, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-protocol_whitelist", "file,pipe", "-i", f"file:{src}"]
        if start:
            argv += ["-ss", f"{start:.3f}"]
        if end:
            argv += ["-to", f"{end:.3f}"]
        expected = (min(end, duration) if end and duration else end or duration)
        if expected is not None:
            expected -= start
        argv += ["-map_metadata", "-1", "-map_chapters", "-1"]  # privacy: drop tags, GPS, chapters

        is_audio_target = target in AUDIO
        if target == "gif":
            vf = []
            vf.append(f"fps={int(o.get('fps', 10))}")
            if o.get("width"):
                vf.append(f"scale={int(o['width'])}:-1:flags=lanczos")
            graph = ",".join(vf) + ",split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer"
            argv += ["-filter_complex", graph, "-an", "-f", "gif"]
        elif is_audio_target:
            codec = AUDIO_TARGET[target]
            argv += ["-vn", "-c:a", A_ENC[codec]]
            if o.get("audio_bitrate_kbps") and target not in LOSSLESS_AUDIO:
                argv += ["-b:a", f"{int(o['audio_bitrate_kbps'])}k"]
            if o.get("sample_rate"):
                argv += ["-ar", str(int(o["sample_rate"]))]
            elif codec == "opus":
                argv += ["-ar", "48000"]
            if o.get("channels"):
                argv += ["-ac", str(int(o["channels"]))]
            if o.get("normalize"):
                argv += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"]
            if MUXER.get(target):
                argv += ["-f", MUXER[target]]
        else:
            vc = o.get("video_codec", "auto")
            vc = DEFAULT_V[target] if vc == "auto" else vc
            if vc not in CONTAINER_V[target]:
                raise ConversionError(E.INVALID_OPTIONS, f"{vc} video cannot be stored in {target.upper()}; "
                                                         f"use one of {CONTAINER_V[target]}")
            argv += ["-c:v", V_ENC[vc]]
            crf = int(o.get("crf", 23))
            if vc in ("h264", "h265"):
                argv += ["-preset", o.get("preset", "medium"), "-crf", str(crf), "-pix_fmt", "yuv420p"]
                if vc == "h265":
                    argv += ["-x265-params", "log-level=error"]
                    if target in ("mp4", "mov"):
                        argv += ["-tag:v", "hvc1"]
            elif vc == "vp9":
                argv += ["-crf", str(min(63, crf + 10)), "-b:v", "0", "-row-mt", "1", "-deadline", "good",
                         "-cpu-used", "4" if o.get("preset") in ("ultrafast", "veryfast", "fast") else "2"]
            elif vc == "av1":
                argv += ["-crf", str(min(63, crf + 10)), "-b:v", "0", "-cpu-used", "6", "-row-mt", "1"]
            elif vc == "mpeg4":
                argv += ["-q:v", str(max(2, min(31, round(crf / 51 * 29) + 2)))]
            vf = []
            if o.get("max_height"):
                h = int(o["max_height"])
                vf.append(f"scale=-2:'min(ih,{h})'")
            if o.get("fps"):
                vf.append(f"fps={int(o['fps'])}")
            if vf:
                argv += ["-vf", ",".join(vf)]
            ac = o.get("audio_codec", "auto")
            if not has_audio or ac == "none":
                argv += ["-an"]
            else:
                ac = DEFAULT_A[target] if ac == "auto" else ac
                if ac not in CONTAINER_A[target]:
                    raise ConversionError(E.INVALID_OPTIONS, f"{ac} audio cannot be stored in {target.upper()}; "
                                                             f"use one of {CONTAINER_A[target]}")
                argv += ["-c:a", A_ENC[ac]]
                if o.get("audio_bitrate_kbps"):
                    argv += ["-b:a", f"{int(o['audio_bitrate_kbps'])}k"]
            if target in ("mp4", "mov"):
                argv += ["-movflags", "+faststart"]
            argv += ["-f", MUXER.get(target) or target]
        if threads:
            argv += ["-threads", str(threads)]  # fair share of cores per concurrent task
        argv += [f"file:{dst}"]
        return argv, expected

    def execute(self, task: TaskSpec, ctx: RunContext) -> list[Output]:
        src = Path(task.inputs[0])
        target = task.input_formats[0] if task.operation in ("compress", "trim") else task.target
        streams = self._streams(src, ctx)
        kinds = {k for k, _ in streams}
        if not kinds:
            raise ConversionError(E.INPUT_CORRUPT, "no audio or video streams found")
        if (target in AUDIO) and "Audio" not in kinds:
            raise ConversionError(E.FORMAT_MISMATCH, "input has no audio track")
        if (target in VIDEO_OUT) and "Video" not in kinds:
            raise ConversionError(E.FORMAT_MISMATCH, "input has no video track")
        duration = self._duration(src, ctx)
        dst = Path(task.out_dir) / f"{task.out_stem}.{target}"
        argv, expected = self.build_argv(task, src, dst, "Audio" in kinds, duration, ctx.threads())

        def on_line(line: str):
            if expected and line.startswith("out_time_us="):
                try:
                    ctx.progress(min(0.99, int(line.split("=", 1)[1]) / 1e6 / expected))
                except ValueError:
                    pass

        res = run(argv, cwd=ctx.workdir, limits=ctx.limits(), on_stdout_line=on_line, cancel=ctx.cancel)
        if res.cancelled:
            raise ConversionError(E.CANCELLED, "cancelled")
        if res.timed_out:
            raise ConversionError(E.ENGINE_TIMEOUT, f"exceeded {ctx.policy.task_timeout_s:.0f}s")
        if res.memory_exceeded:
            raise ConversionError(E.RESOURCE_LIMIT, f"memory limit {ctx.policy.task_memory_mb} MB exceeded")
        if res.returncode != 0 or not dst.exists():
            msg = (res.stderr.strip().splitlines() or [f"exit {res.returncode}"])[-1]
            code = E.INPUT_CORRUPT if re.search(r"Invalid data|moov atom not found|could not find codec", msg, re.I) else E.ENGINE_FAILED
            raise ConversionError(code, msg.replace(str(ctx.workdir), "<scratch>")[:300])
        ctx.progress(1.0)
        expect = {"duration": expected, "video": target in VIDEO_OUT, "audio": target in AUDIO}
        return [Output(dst, target, expect)]

    def verify(self, out: Output, ctx: RunContext) -> dict:
        res = run([self.exe, "-hide_banner", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                   "-i", f"file:{out.path}", "-f", "null", "-"], cwd=ctx.workdir, limits=ctx.limits())
        if res.returncode != 0 or re.search(r"(?i)error|invalid|corrupt", res.stderr):
            raise ConversionError(E.OUTPUT_INVALID, f"output does not decode cleanly: {res.stderr.strip()[-200:]}")
        streams = self._streams(out.path, ctx)
        kinds = {k for k, _ in streams}
        if out.expect.get("video") and "Video" not in kinds:
            raise ConversionError(E.OUTPUT_INVALID, "output has no video stream")
        if out.expect.get("audio") and "Audio" not in kinds:
            raise ConversionError(E.OUTPUT_INVALID, "output has no audio stream")
        dur = self._duration(out.path, ctx)
        exp = out.expect.get("duration")
        if exp and out.fmt != "gif" and (dur is None or abs(dur - exp) > max(0.5, exp * 0.03)):
            raise ConversionError(E.OUTPUT_INVALID, f"duration {dur}s, expected ~{exp:.2f}s")
        return {"duration": dur, "streams": [f"{k}:{c}" for k, c in streams]}
