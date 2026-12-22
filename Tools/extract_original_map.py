#!/usr/bin/env python3
"""Extract the original star map (stars, colors, clouds, entry hexes) into JSON.

Reads the local-only "Original Game Specs/Map_22x17_color.pdf" (not in the repo)
and writes Server/data/maps/original.json.

Requires: poppler-utils (pdftotext, pdftoppm) and Pillow.

Usage: python3 Tools/extract_original_map.py
"""
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "Original Game Specs" / "Map_22x17_color.pdf"
OUT = ROOT / "Server" / "data" / "maps" / "original.json"

COLS = [chr(ord("A") + i) for i in range(26)] + ["AA", "BB", "CC", "DD", "EE", "FF"]
RENAME = {"Kapetyn": "Kapteyn", "Kapetin": "Kapteyn", "Caphei": "Cephei", "Hamai": "Hamal"}
SCALE = 2.0  # render at 144 dpi = 2 px per PDF point

# Grid geometry measured from hex labels in the PDF (points).
X0, DX = 41.2, 48.4
Y_EVEN, Y_ODD, DY = 51.7, 79.8, 56.25
CLOUD_RGB = (200, 214, 230)


def center(c, r):
    return X0 + DX * c, (Y_EVEN if c % 2 == 0 else Y_ODD) + DY * (r - 1)


def rows_in(c):
    return 21 if c % 2 == 0 else 20


def neighbors(c, r):
    if c % 2 == 0:
        d = [(0, -1), (0, 1), (-1, -1), (-1, 0), (1, -1), (1, 0)]
    else:
        d = [(0, -1), (0, 1), (-1, 0), (-1, 1), (1, 0), (1, 1)]
    return [(c + a, r + b) for a, b in d]


def color_name(p):
    r, g, b = p
    if r > 200 and g < 80 and b < 80:
        return "red"
    if r > 200 and 100 < g < 190 and b < 80:
        return "orange"
    if r > 200 and g > 200 and b < 120:
        return "yellow"
    if g > 100 and r < 80 and b < 100:
        return "green"
    if b > 150 and r < 80:
        return "blue"
    raise ValueError(f"unknown star color {p}")


def main():
    if not PDF.exists():
        sys.exit(f"missing {PDF}")
    tmp = Path(tempfile.mkdtemp())
    subprocess.run(["pdftotext", "-bbox", str(PDF), str(tmp / "map.html")], check=True)
    subprocess.run(["pdftoppm", "-r", "144", "-png", str(PDF), str(tmp / "map")], check=True)
    im = Image.open(next(tmp.glob("map*.png"))).convert("RGB")

    hexes = [(c, r) for c in range(32) for r in range(1, rows_in(c) + 1)]
    words = re.findall(
        r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>',
        (tmp / "map.html").read_text(),
    )
    pos = defaultdict(list)
    entries = {}
    for x0, y0, x1, y1, t in words:
        x, y = (float(x0) + float(x1)) / 2, (float(y0) + float(y1)) / 2
        if re.fullmatch(r"[A-Z]{1,2}\d{1,2}", t):
            continue
        if re.fullmatch(r"\d", t):
            entries[t] = (x, y)
            continue
        pos[t].append((x, y))

    def nearest(x, y):
        return min(hexes, key=lambda h: (center(*h)[0] - x) ** 2 + (center(*h)[1] - y) ** 2)

    stars = []
    for name, ps in pos.items():
        x = sum(p[0] for p in ps) / len(ps)
        y = sum(p[1] for p in ps) / len(ps)
        c, r = nearest(x, y)
        best = max(
            (im.getpixel((int((x + dx) * SCALE), int((y + dy) * SCALE))) for dx in range(-8, 9) for dy in range(-8, 9)),
            key=lambda p: max(p) - min(p),
        )
        stars.append({"name": RENAME.get(name, name), "hex": f"{COLS[c]}{r}", "color": color_name(best)})
    stars.sort(key=lambda s: s["name"])

    clouds = set()
    for c, r in hexes:
        x, y = center(c, r)
        votes = 0
        for dx, dy in [(-20, 0), (20, 0), (-12, -14), (12, -14), (-12, 16), (12, 16)]:
            p = im.getpixel((int((x + dx) * SCALE), int((y + dy) * SCALE)))
            if all(abs(p[i] - CLOUD_RGB[i]) < 15 for i in range(3)):
                votes += 1
        if votes >= 3:
            clouds.add((c, r))
    groups, seen = [], set()
    for h in sorted(clouds):
        if h in seen:
            continue
        stack, comp = [h], []
        seen.add(h)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for n in neighbors(*cur):
                if n in clouds and n not in seen:
                    seen.add(n)
                    stack.append(n)
        groups.append(sorted(f"{COLS[c]}{r}" for c, r in comp))

    entry_hexes = {}
    for num, (x, y) in sorted(entries.items()):
        c, r = nearest(x, y)
        entry_hexes[num] = f"{COLS[c]}{r}"

    data = {
        "id": "original",
        "name": "Original map",
        "grid": {
            "columns": COLS,
            "rows_even_columns": 21,
            "rows_odd_columns": 20,
            "layout": "flat-top columns; columns A, C, E... (index 0, 2, 4...) sit half a hex higher than B, D, F...",
            "neighbors_even_column": [[0, -1], [0, 1], [-1, -1], [-1, 0], [1, -1], [1, 0]],
            "neighbors_odd_column": [[0, -1], [0, 1], [-1, 0], [-1, 1], [1, 0], [1, 1]],
        },
        "entry_hexes": entry_hexes,
        "stars": stars,
        "clouds": groups,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {OUT}: {len(stars)} stars, {len(groups)} clouds ({len(clouds)} hexes), entries {entry_hexes}")


if __name__ == "__main__":
    main()
