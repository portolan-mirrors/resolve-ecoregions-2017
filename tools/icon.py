#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: a leaf over four biome colours.

No third-party logo. The four bands are RESOLVE's COLOR_BIO values for
tropical moist forest, temperate broadleaf forest, tropical grassland and
desert. stac-js rejects SVG icons, hence PNG.

    python3 tools/icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
bands = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(bands)
cols = ["#38A700", "#00734C", "#FEAA01", "#CC6767"]
h = S / len(cols)
for i, c in enumerate(cols):
    d.rectangle([0, i * h, S, (i + 1) * h], fill=c)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill=255)
img.paste(bands, (0, 0), mask)
d = ImageDraw.Draw(img)
# Leaf: the intersection of two circles, with a midrib.
leaf = Image.new("L", (S, S), 0)
a, b = Image.new("L", (S, S), 0), Image.new("L", (S, S), 0)
ImageDraw.Draw(a).ellipse([20, 60, 196, 236], fill=255)
ImageDraw.Draw(b).ellipse([60, 20, 236, 196], fill=255)
leaf.paste(a, (0, 0), b)
img.paste(Image.new("RGBA", (S, S), "#f5f5f0"), (0, 0), leaf)
d.line([(70, 186), (186, 70)], fill="#2f5d1e", width=8)
img.resize((64, 64), Image.LANCZOS).save(OUT)
print(OUT)
