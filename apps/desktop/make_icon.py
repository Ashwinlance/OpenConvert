"""Render the OpenConvert mark (same geometry as apps/web/public/favicon.svg) to a 1024 px PNG.

    python apps/desktop/make_icon.py && npx tauri icon apps/desktop/icon.png -o apps/desktop/src-tauri/icons
"""
from pathlib import Path

from PIL import Image, ImageDraw

S = 4 * 16           # supersampling × (1024 / 64 viewBox units)
NAVY, TEAL, BLUE = (16, 24, 39, 255), (57, 214, 197, 255), (96, 165, 250, 255)


def u(*xy):  # viewBox units -> pixels
    return [v * S for v in xy]


img = Image.new("RGBA", (64 * S, 64 * S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle(u(0, 0, 64, 64), radius=15 * S, fill=NAVY)


def arrow_stroke(center, r, start, end, line_to, color):
    cx, cy = center
    w = 6 * S
    h = 3  # Pillow strokes arcs inward from the box edge: grow the box by half the width to centre the stroke
    d.arc(u(cx - r - h, cy - r - h, cx + r + h, cy + r + h), start, end, fill=color, width=w)
    import math
    sx, sy = cx + r * math.cos(math.radians(start)), cy + r * math.sin(math.radians(start))
    ex, ey = cx + r * math.cos(math.radians(end)), cy + r * math.sin(math.radians(end))
    d.line(u(ex, ey, *line_to), fill=color, width=w)
    for px, py in ((sx, sy),):  # round cap at the free end
        d.ellipse(u(px - 3, py - 3, px + 3, py + 3), fill=color)


arrow_stroke((28, 26), 13, 180, 270, (40, 13), TEAL)          # M15 26 a13 13 0 0 1 13-13 h12
d.polygon(u(38, 6, 48, 13, 38, 20), fill=TEAL)                # arrow head →
arrow_stroke((36, 38), 13, 0, 90, (24, 51), BLUE)             # M49 38 a13 13 0 0 1 -13 13 H24
d.polygon(u(26, 44, 16, 51, 26, 58), fill=BLUE)               # arrow head ←

out = Path(__file__).with_name("icon.png")
img.resize((1024, 1024), Image.Resampling.LANCZOS).save(out)
print(out)
