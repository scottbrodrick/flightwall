"""Airline logo lookup.

Logos are pixel-art PNGs at ``assets/logos/<ICAO>.png`` (e.g. ``UAL.png``), drawn or converted at
their final size so nothing is scaled at runtime (D-014). When no logo file exists we draw a
clearly generic badge with the airline's code, never someone else's logo.

The logos are built by ``tools/logos/build_logos.py`` from the Soaring Symbols collection (SVG
marks, keyed by ICAO code) plus hand-made tiles for common carriers it lacks; see
``assets/logos/README.md`` for source and trademark notes (D-023). Nothing is fetched at runtime.
"""
from __future__ import annotations

import json
import re
import zlib
from functools import lru_cache

from PIL import Image


# Brand-ish badge colors for carriers common around Chicago (colors only, no artwork).
_BADGE_COLORS: dict[str, tuple[int, int, int]] = {
    "UAL": (0, 60, 160),
    "AAL": (150, 160, 170),
    "DAL": (170, 20, 40),
    "SWA": (40, 70, 160),
    "SKW": (0, 40, 100),
    "ENY": (120, 130, 140),
    "RPA": (0, 60, 140),
    "JBU": (0, 50, 130),
    "ASA": (0, 70, 110),
    "NKS": (180, 160, 0),
    "FFT": (0, 110, 60),
    "DLH": (0, 30, 80),
    "BAW": (20, 40, 110),
    "ACA": (180, 20, 30),
    "FDX": (80, 30, 130),
    "UPS": (90, 60, 20),
}


_CALLSIGN = re.compile(r"^([A-Z]{3})\d")


@lru_cache(maxsize=1)
def logo_index() -> dict[str, dict]:
    """ICAO airline code -> {name, iata, source} for every logo we ship."""
    from ..render.bdf import assets_dir

    path = assets_dir() / "logos" / "airlines.json"
    return json.loads(path.read_text()) if path.exists() else {}


def airline_code_for(airline_icao: str | None, callsign: str | None) -> str | None:
    """ICAO airline code to use for the logo.

    Prefer the airline from metadata; otherwise use the callsign's 3-letter operator prefix when it
    is followed by a digit (``UAL1544`` -> ``UAL``) and we know that code. Registrations such as
    ``N172SP`` and military callsigns such as ``REACH342`` never match.
    """
    if airline_icao:
        return airline_icao.upper()
    m = _CALLSIGN.match((callsign or "").strip().upper())
    if m and m.group(1) in logo_index():
        return m.group(1)
    return None


def has_logo(icao: str | None) -> bool:
    from ..render.bdf import assets_dir

    return bool(icao) and (assets_dir() / "logos" / f"{icao.upper()}.png").exists()


def _badge_color(code: str) -> tuple[int, int, int]:
    if code in _BADGE_COLORS:
        return _BADGE_COLORS[code]
    h = zlib.crc32(code.encode())
    return (40 + h % 120, 40 + (h >> 8) % 120, 40 + (h >> 16) % 120)


@lru_cache(maxsize=128)
def get_logo(icao: str | None, size: int, label: str | None = None) -> Image.Image | None:
    """Return an RGB ``size``×``size`` logo, a generic badge, or None if there is nothing to show."""
    from ..render.bdf import assets_dir  # local import: render imports logos

    if icao:
        path = assets_dir() / "logos" / f"{icao.upper()}.png"
        if path.exists():
            img = Image.open(path).convert("RGB")
            if img.size != (size, size):
                # Logos should be authored at size; NEAREST keeps hard pixel edges if they aren't.
                img = img.resize((size, size), Image.NEAREST)
            return img
    text = (label or icao or "").upper()[:3]
    if not text:
        return None
    return _badge(text, size, _badge_color((icao or text).upper()))


def _badge(text: str, size: int, bg: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (size, size), (0, 0, 0))
    px = img.load()
    r = max(2, size // 8)  # corner radius
    for y in range(size):
        for x in range(size):
            dx = max(r - x, x - (size - 1 - r), 0)
            dy = max(r - y, y - (size - 1 - r), 0)
            if dx * dx + dy * dy <= r * r:
                px[x, y] = bg
    from ..render.bdf import load_font

    font = load_font("7x13B" if size >= 28 else "5x7")
    if font.text_width(text) > size - 2:
        font = load_font("5x7")
    tw = font.text_width(text)
    th = font.ink_height()
    font.draw(img, ((size - tw) // 2, (size - th) // 2 - (font.ascent - th)), text, (255, 255, 255))
    return img
