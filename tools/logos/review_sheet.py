"""Render logos as simulated LEDs for review: python tools/logos/review_sheet.py OUT.png [ICAO ...]"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from flightwall.display.simulator import SimConfig, render_panels  # noqa: E402
from flightwall.logos import get_logo, logo_index  # noqa: E402

TOP = ("UAL AAL SWA DAL NKS FFT ASA JBU SKW ENY RPA JIA EDV GJS AAY MXY SCX ACA "
       "FDX UPS GTI CKS ABX ATN").split()
PER_ROW, GAP = 5, 8   # one row of logos per simulated 192×64 frame


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sim-out/logos.png")
    codes = [c.upper() for c in sys.argv[2:]] or TOP
    idx = logo_index()
    cfg = SimConfig(panels=3, px_per_mm=2.2, show_boundaries=False)
    cell = round(cfg.pitch_mm * cfg.px_per_mm)
    f_title, f_lab = ImageFont.load_default(size=30), ImageFont.load_default(size=17)
    blocks = []
    for i in range(0, len(codes), PER_ROW):
        chunk = codes[i:i + PER_ROW]
        frame = Image.new("RGB", (192, 64))
        x0 = (192 - (PER_ROW * 32 + (PER_ROW - 1) * GAP)) // 2
        pos = []
        for j, code in enumerate(chunk):
            x, y = x0 + j * (32 + GAP), 16
            frame.paste(get_logo(code, 32), (x, y))
            pos.append((code, x, y))
        blocks.append((render_panels(frame, cfg), pos))
    W = blocks[0][0].width + 40
    H = 60 + sum(b.height + 34 for b, _ in blocks)
    sheet = Image.new("RGB", (W, H), (22, 22, 26))
    d = ImageDraw.Draw(sheet)
    d.text((20, 14), "FlightWall airline logos - 32x32 LEDs", fill=(240, 240, 245), font=f_title)
    y = 60
    for face, pos in blocks:
        sheet.paste(face, (20, y))
        for code, x, _ in pos:
            name = idx.get(code, {}).get("name", code)
            d.text((20 + x * cell, y + face.height - 22), code, fill=(200, 200, 210), font=f_lab)
            d.text((20 + x * cell, y + face.height + 4), name[:22], fill=(150, 150, 160), font=f_lab)
        y += face.height + 34
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out)


if __name__ == "__main__":
    main()
