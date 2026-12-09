"""Minimal BDF bitmap-font loader and pixel-exact text drawing for Pillow.

Pillow can only use BDF fonts after converting them to its own .pil format; parsing BDF directly
keeps fonts as plain editable text files, gives exact control over glyph placement, and has no
anti-aliasing by construction.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Glyph:
    width: int           # bitmap width
    height: int          # bitmap height
    x_off: int           # BBX x offset from pen position
    y_off: int           # BBX y offset of the bitmap bottom from the baseline (up is positive)
    advance: int         # DWIDTH x
    rows: tuple[int, ...]  # one int per row, MSB = leftmost pixel, width bits


class BdfFont:
    def __init__(self, name: str, glyphs: dict[int, Glyph], ascent: int, descent: int):
        self.name = name
        self.glyphs = glyphs
        self.ascent = ascent
        self.descent = descent
        self.fallback = glyphs.get(ord("?"))

    @property
    def height(self) -> int:
        return self.ascent + self.descent

    def glyph(self, ch: str) -> Glyph | None:
        return self.glyphs.get(ord(ch), self.fallback)

    def text_width(self, text: str, spacing: int = 0) -> int:
        """Advance width of ``text`` in pixels (``spacing`` extra px between characters)."""
        total = 0
        for i, ch in enumerate(text):
            g = self.glyph(ch)
            if g:
                total += g.advance + (spacing if i < len(text) - 1 else 0)
        return total

    def ink_height(self, text: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") -> int:
        """Height of capitals/digits above the baseline (cap height)."""
        return max((g.height + g.y_off) for ch in text if (g := self.glyph(ch)))

    def draw(self, img: Image.Image, xy: tuple[int, int], text: str, color: Color, spacing: int = 0) -> int:
        """Draw ``text`` with the top of the font's ascent at ``xy``. Returns the advance width."""
        x, top = xy
        baseline = top + self.ascent
        px = img.load()
        w, h = img.size
        for ch in text:
            g = self.glyph(ch)
            if g is None:
                continue
            gy0 = baseline - (g.y_off + g.height)
            for r, bits in enumerate(g.rows):
                yy = gy0 + r
                if not 0 <= yy < h or not bits:
                    continue
                for c in range(g.width):
                    if bits & (1 << (g.width - 1 - c)):
                        xx = x + g.x_off + c
                        if 0 <= xx < w:
                            px[xx, yy] = color
            x += g.advance + spacing
        return x - xy[0] - (spacing if text else 0)


def parse_bdf(path: Path) -> BdfFont:
    glyphs: dict[int, Glyph] = {}
    ascent = descent = 0
    enc = adv = None
    bbx = (0, 0, 0, 0)
    rows: list[int] | None = None
    with open(path, encoding="latin-1") as f:
        for raw in f:
            line = raw.strip()
            if rows is not None:
                if line == "ENDCHAR":
                    w, hgt, xo, yo = bbx
                    if enc is not None and enc >= 0:
                        nbits = ((w + 7) // 8) * 8
                        glyphs[enc] = Glyph(w, hgt, xo, yo, adv if adv is not None else w,
                                            tuple(r >> (nbits - w) for r in rows))
                    rows, enc, adv = None, None, None
                else:
                    rows.append(int(line, 16) if line else 0)
                continue
            key, _, val = line.partition(" ")
            if key == "FONT_ASCENT":
                ascent = int(val)
            elif key == "FONT_DESCENT":
                descent = int(val)
            elif key == "ENCODING":
                enc = int(val.split()[0])
            elif key == "DWIDTH":
                adv = int(val.split()[0])
            elif key == "BBX":
                bbx = tuple(int(v) for v in val.split())  # type: ignore[assignment]
            elif key == "BITMAP":
                rows = []
    return BdfFont(path.stem, glyphs, ascent, descent)


def assets_dir() -> Path:
    import os

    env = os.environ.get("FLIGHTWALL_ASSETS")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3] / "assets"


@lru_cache(maxsize=None)
def load_font(name: str) -> BdfFont:
    """Load ``assets/fonts/<name>.bdf`` (cached)."""
    path = assets_dir() / "fonts" / f"{name}.bdf"
    if not path.exists():
        raise FileNotFoundError(f"font not found: {path}")
    return parse_bdf(path)
