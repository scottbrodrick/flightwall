"""Hand-made 32×32 tiles for common carriers missing from Soaring Symbols (mostly wordmark-only
airlines, regionals and cargo). Drawn with the project's bitmap fonts on brand-colored tiles.

Each spec: name, iata, bg (tile color or None for black), lines [(text, font, color)],
optional bars [(x0, y0, x1, y1, color)] drawn before the text.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from flightwall.render.bdf import load_font  # noqa: E402

SIZE = 32
WHITE, BLACK = (255, 255, 255), (0, 0, 0)

HANDMADE: dict[str, dict] = {
    "ASA": {"name": "Alaska Airlines", "iata": "AS", "bg": (0, 40, 90),       # collection has wordmark only
            "bars": [(3, 25, 28, 26, (0, 180, 200))],
            "lines": [("Alaska", "5x8", WHITE)]},
    "NKS": {"name": "Spirit Airlines", "iata": "NK", "bg": None,   # yellow on black reads better than unlit text
            "bars": [(2, 22, 29, 23, (255, 222, 0))],
            "lines": [("spirit", "5x8", (255, 222, 0))]},
    "JBU": {"name": "JetBlue", "iata": "B6", "bg": (0, 30, 140),
            "lines": [("jet", "6x10", WHITE), ("Blue", "6x10", (80, 170, 255))]},
    "SKW": {"name": "SkyWest Airlines", "iata": "OO", "bg": (10, 35, 90),
            "lines": [("SKY", "7x13B", WHITE), ("WEST", "5x7", (120, 180, 255))]},
    "ENY": {"name": "Envoy Air", "iata": "MQ", "bg": None,
            "bars": [(2, 24, 29, 25, (200, 30, 40)), (2, 27, 29, 28, (30, 120, 220))],
            "lines": [("envoy", "6x10", WHITE)]},
    "RPA": {"name": "Republic Airways", "iata": "YX", "bg": (0, 40, 100),
            "bars": [(3, 25, 28, 26, (200, 30, 40))],
            "lines": [("REPUBLIC", "4x6", WHITE)]},
    "JIA": {"name": "PSA Airlines", "iata": "OH", "bg": None,
            "bars": [(2, 24, 29, 25, (30, 120, 220))],
            "lines": [("PSA", "7x13B", WHITE)]},
    "EDV": {"name": "Endeavor Air", "iata": "9E", "bg": None,
            "bars": [(2, 24, 29, 25, (200, 20, 40))],
            "lines": [("ENDEAVOR", "4x6", WHITE)]},
    "GJS": {"name": "GoJet Airlines", "iata": "G7", "bg": None,
            "lines": [("Go", "7x13B", (0, 170, 80)), ("Jet", "6x10", WHITE)]},
    "SCX": {"name": "Sun Country Airlines", "iata": "SY", "bg": (0, 30, 80),
            "bars": [(3, 3, 28, 4, (255, 120, 0))],
            "lines": [("SUN", "7x13B", (255, 140, 0)), ("COUNTRY", "4x6", WHITE)]},
    "FDX": {"name": "FedEx Express", "iata": "FX", "bg": None,     # black: dark purple vanishes on white LEDs
            "lines": [("Fed", "7x13B", (150, 80, 230)), ("Ex", "7x13B", (255, 102, 0))]},
    "UPS": {"name": "UPS Airlines", "iata": "5X", "draw": "UPS"},     # pixel shield, see draw_ups_shield
    "GTI": {"name": "Atlas Air", "iata": "5Y", "bg": (0, 40, 110),
            "bars": [(3, 25, 28, 26, (200, 30, 40))],
            "lines": [("ATLAS", "5x7", WHITE), ("AIR", "5x7", (150, 190, 255))]},
    "CKS": {"name": "Kalitta Air", "iata": "K4", "bg": None,
            "bars": [(2, 24, 29, 25, (200, 30, 40))],
            "lines": [("KALITTA", "4x6", WHITE)]},
    "ABX": {"name": "ABX Air", "iata": "GB", "bg": (0, 60, 140),
            "lines": [("ABX", "7x13B", WHITE)]},
    "ATN": {"name": "Air Transport International", "iata": "8C", "bg": None,
            "lines": [("ATI", "7x13B", (60, 150, 255))]},
    "ANA": {"name": "All Nippon Airways", "iata": "NH", "bg": WHITE,
            "bars": [(3, 24, 28, 25, (0, 175, 240))],
            "lines": [("ANA", "7x13B", (0, 20, 110))]},
}


def render_handmade(spec: dict) -> Image.Image:
    if spec.get("draw"):
        return CUSTOM[spec["draw"]]()
    img = Image.new("RGB", (SIZE, SIZE), BLACK)
    d = ImageDraw.Draw(img)
    if spec.get("bg"):
        d.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=4, fill=spec["bg"])
    for x0, y0, x1, y1, c in spec.get("bars", []):
        d.rectangle((x0, y0, x1, y1), fill=c)
    lines = spec["lines"]
    fonts = [load_font(f) for _, f, _ in lines]
    caps = [f.ink_height("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for f in fonts]
    gap = 3
    total = sum(caps) + gap * (len(lines) - 1)
    has_low_bar = any(y0 >= 20 for _, y0, _, _, _ in spec.get("bars", []))
    y = (SIZE - total) // 2 - (3 if has_low_bar else 0)
    for (text, _, color), f, cap in zip(lines, fonts, caps):
        x = (SIZE - f.text_width(text)) // 2
        f.draw(img, (x, y - (f.ascent - cap)), text, color)
        y += cap + gap
    return img


def _snap(img: Image.Image, palette: list[tuple[int, int, int]], size: int = SIZE) -> Image.Image:
    """Area-average a supersampled drawing down to size×size and snap each pixel to the palette."""
    small = img.resize((size, size), Image.BOX)
    px = small.load()
    for y in range(size):
        for x in range(size):
            c = px[x, y]
            px[x, y] = min(palette, key=lambda p: sum((a - b) ** 2 for a, b in zip(c, p)))
    return small


def draw_ups_shield() -> Image.Image:
    """UPS brown shield with the gold bow sweeping across its top and gold 'ups' lettering."""
    S = 8                                    # supersampling factor
    W = SIZE * S
    brown, gold = (150, 88, 32), (255, 181, 0)   # brighter than print brown, which vanishes on LEDs
    l, r = 5 * S, 27 * S                     # shield sides
    # shield mask: domed top, straight sides, rounded point at the bottom
    shield = Image.new("L", (W, W), 0)
    m = ImageDraw.Draw(shield)
    m.ellipse((l, 0, r, 4 * S), fill=255)
    m.rectangle((l, 2 * S, r, 17 * S), fill=255)
    m.ellipse((l, 4 * S, r, 31 * S), fill=255)
    # bow mask: band between two large circles, rising from left to the top-right corner
    bow = Image.new("L", (W, W), 0)
    b = ImageDraw.Draw(bow)
    b.ellipse((-10 * S, 3 * S, 50 * S, 63 * S), fill=255)
    b.ellipse((-10 * S, 6 * S, 50 * S, 66 * S), fill=0)
    big = Image.new("RGB", (W, W), BLACK)
    big.paste(brown, (0, 0), shield)
    from PIL import ImageChops
    big.paste(gold, (0, 0), ImageChops.multiply(bow, shield))
    img = _snap(big, [BLACK, brown, gold])
    f = load_font("5x7")
    f.draw(img, ((SIZE - f.text_width("ups")) // 2 + 1, 13), "ups", gold)
    return img


CUSTOM = {"UPS": draw_ups_shield}
