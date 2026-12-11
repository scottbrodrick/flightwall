"""Hand-drawn pixel-art icons. '#' = lit pixel, '.' = off. Drawn at native resolution (D-014)."""
from __future__ import annotations

from PIL import Image

Color = tuple[int, int, int]

# 11×7 airliner seen from above, nose pointing right.
PLANE_RIGHT = (
    "....#......",
    "....##.....",
    "#...###....",
    "##########.",
    "#...###....",
    "....##.....",
    "....#......",
)

# 5×5 status arrows (solid triangles read better than stemmed arrows at this size).
ARROW_UP = (
    ".....",
    "..#..",
    ".###.",
    "#####",
    ".....",
)
ARROW_DOWN = tuple(reversed(ARROW_UP))
LEVEL = (
    ".#...",
    ".##..",
    ".###.",
    ".##..",
    ".#...",
)


def size(icon: tuple[str, ...]) -> tuple[int, int]:
    return len(icon[0]), len(icon)


def draw_icon(img: Image.Image, xy: tuple[int, int], icon: tuple[str, ...], color: Color) -> None:
    px = img.load()
    w, h = img.size
    x0, y0 = xy
    for r, row in enumerate(icon):
        for c, ch in enumerate(row):
            if ch == "#" and 0 <= x0 + c < w and 0 <= y0 + r < h:
                px[x0 + c, y0 + r] = color

# 17×15 airliner for the generic badge (aircraft without a known airline), nose pointing right.
PLANE_BIG = (
    "........##.......",
    "........###......",
    "........####.....",
    ".........####....",
    "##........####...",
    ".##.......#####..",
    ".###############.",
    "..##############.",
    ".###############.",
    ".##.......#####..",
    "##........####...",
    ".........####....",
    "........####.....",
    "........###......",
    "........##.......",
)

# 7×11 airliner pointing down (origin above, destination below), derived from PLANE_RIGHT.
PLANE_DOWN = tuple("".join(PLANE_RIGHT[r][c] for r in range(len(PLANE_RIGHT))) for c in range(len(PLANE_RIGHT[0])))
