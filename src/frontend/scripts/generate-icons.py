#!/usr/bin/env python3
import os
from PIL import Image, ImageDraw

BG = (7, 7, 15, 255)
GREEN = (57, 255, 20, 255)
CYAN = (0, 240, 255, 255)
MAGENTA = (255, 0, 200, 255)

GLYPH = [
    "................",
    ".......##.......",
    "......###.......",
    "......####......",
    ".....######.....",
    ".....######.....",
    "###############.",
    ".#############..",
    "..###########...",
    "...#########....",
    "....#######.....",
    "....##.#.##.....",
    "...##..#..##....",
    "..#....#....#...",
    "................",
    "................",
]

ACCENT = {
    (1, 1), (2, 1), (12, 13), (13, 13), (14, 12), (2, 12),
}

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(BASE, "public", "icons")
RES = os.path.join(BASE, "resources")


def render(size: int, glyph_ratio: float, radius: int = 0, bg=BG) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if radius:
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=bg)
    else:
        d.rectangle([0, 0, size - 1, size - 1], fill=bg)

    cols = len(GLYPH[0])
    rows = len(GLYPH)
    cell = int(size * glyph_ratio / cols)
    ox = (size - cell * cols) // 2
    oy = (size - cell * rows) // 2

    for y, row in enumerate(GLYPH):
        for x, ch in enumerate(row):
            if ch != "#":
                continue
            color = CYAN if (x, y) in ACCENT else GREEN
            x0 = ox + x * cell
            y0 = oy + y * cell
            d.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=color)

    d.rectangle([ox, oy + cell * rows, ox + cell * cols - 1, oy + cell * rows + max(1, cell // 3)], fill=MAGENTA)
    return img


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


save(render(192, 0.74), os.path.join(ICONS, "icon-192.png"))
save(render(512, 0.74), os.path.join(ICONS, "icon-512.png"))
save(render(512, 0.58), os.path.join(ICONS, "icon-maskable-512.png"))
save(render(180, 0.70), os.path.join(ICONS, "apple-touch-icon.png"))
save(render(1024, 0.74), os.path.join(RES, "icon.png"))
save(render(2732, 0.32), os.path.join(RES, "splash.png"))

rects = []
for y, row in enumerate(GLYPH):
    for x, ch in enumerate(row):
        if ch == "#":
            color = "#00f0ff" if (x, y) in ACCENT else "#39ff14"
            rects.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{color}"/>')
svg = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">'
    '<rect width="16" height="16" fill="#07070f"/>' + "".join(rects) + "</svg>"
)
with open(os.path.join(ICONS, "favicon.svg"), "w") as fh:
    fh.write(svg)

print("icons written")
