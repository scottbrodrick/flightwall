"""Render layout-comparison mockups as simulated LED panels.

    python tools/mockups/make_mockups.py [out_dir] [--panels 3]

Writes one PNG per layout option, each showing three sample flights (full data, missing route,
private/GA), sized to read comfortably on a phone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_options import layout_board, layout_route_first, layout_three_panels  # noqa: E402

from flightwall.display.simulator import SimConfig, render_panels  # noqa: E402
from flightwall.render import get_theme, render_standard  # noqa: E402
from flightwall.sim.samples import load_samples  # noqa: E402

FLIGHTS = [("Airliner, full data", "united_climb"),
           ("Missing route", "military_minimal"),
           ("Private / general aviation", "cessna_ga")]
OPTIONS = {
    "A-current": ("Option A - Chosen layout (with divider)", lambda s, w: render_standard(s, get_theme("airport_board"), w, 64)),
    "B-route-first": ("Option B - Route first", lambda s, w: layout_route_first(s, w)),
    "C-one-panel-per-topic": ("Option C - One panel per topic (who | where | how)", lambda s, w: layout_three_panels(s, w)),
    "D-departure-board": ("Option D - Departure board rows", lambda s, w: layout_board(s, w)),
}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("out", nargs="?", default="sim-out/mockups")
    p.add_argument("--panels", type=int, default=3)
    a = p.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    samples = load_samples()
    width = 64 * a.panels
    cfg = SimConfig(panels=a.panels, px_per_mm=2.2 if a.panels >= 3 else 3.0)
    f1, f2 = ImageFont.load_default(size=34), ImageFont.load_default(size=24)
    for key, (title, fn) in OPTIONS.items():
        faces = [(lbl, render_panels(fn(samples[sid], width), cfg)) for lbl, sid in FLIGHTS]
        W = faces[0][1].width + 40
        H = 70 + sum(f.height + 50 for _, f in faces)
        sheet = Image.new("RGB", (W, H), (22, 22, 26))
        d = ImageDraw.Draw(sheet)
        d.text((20, 18), title, fill=(240, 240, 245), font=f1)
        y = 70
        for lbl, face in faces:
            d.text((20, y + 8), lbl, fill=(150, 150, 160), font=f2)
            sheet.paste(face, (20, y + 42))
            y += face.height + 50
        sheet.save(out / f"{key}.png")
        print(out / f"{key}.png")


if __name__ == "__main__":
    main()
