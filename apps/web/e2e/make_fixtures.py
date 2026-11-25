"""Generate synthetic e2e fixtures (no third-party content). Usage: python make_fixtures.py <out_dir>"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)

im = Image.new("RGBA", (640, 400), (16, 24, 39, 255))
d = ImageDraw.Draw(im)
d.ellipse((220, 100, 420, 300), fill=(57, 214, 197, 255))
d.rectangle((40, 40, 200, 120), fill=(96, 165, 250, 180))
im.save(out / "picture.png")
(out / "really-a-png.pdf").write_bytes((out / "picture.png").read_bytes())

for name, n in (("three-pages.pdf", 3), ("two-pages.pdf", 2)):
    pages = [Image.new("RGB", (595, 842), (30 * i, 120, 200)) for i in range(n)]
    pages[0].save(out / name, "PDF", save_all=True, append_images=pages[1:], resolution=72)

try:
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:  # noqa: BLE001
    ff = "ffmpeg"
run = lambda *a: subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", *a], check=True)  # noqa: E731
run("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=3", "-ac", "2", str(out / "tone.wav"))
run("-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=3", "-f", "lavfi", "-i",
    "sine=frequency=660:sample_rate=48000:duration=3", "-c:v", "libx264", "-preset", "veryfast",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out / "clip.mp4"))
print("fixtures ready in", out)
