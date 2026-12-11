"""Build 32×32 LED airline logos from the Soaring Symbols SVG collection.

    pip install cairosvg              # build-time only; the Pi never needs it
    npm pack soaring-symbols@0.6.5 && tar xzf soaring-symbols-0.6.5.tgz
    python tools/logos/build_logos.py package/  [--only UAL,AAL] [--sheet sim-out/logos.png]

For each airline with an ICAO code it renders the icon SVG large, trims it, shrinks it into a
30×30 box with area averaging, then snaps every pixel to the airline's own brand colors (taken from
the SVG) or black. Snapping keeps edges crisp on LEDs instead of muddy anti-aliased fringes.
Per-airline settings in tuning.py adjust the variant, threshold, padding, background tile and
colors for the airlines seen most often over Naperville. Hand-drawn logos (handmade.py) cover
common carriers the collection lacks and always win.

Output: assets/logos/<ICAO>.png (RGB, black background) and assets/logos/airlines.json
(ICAO -> name/IATA from the MIT-licensed catalog, used for callsign-prefix lookup).
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))

from tuning import DEFAULT, TUNING  # noqa: E402

SIZE = 32


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def svg_colors(svg: str) -> list[tuple[int, int, int]]:
    found = re.findall(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", svg)
    out: list[tuple[int, int, int]] = []
    for c in found:
        rgb = _hex(c)
        if rgb not in out:
            out.append(rgb)
    if re.search(r'fill="(white|#fff\b|#ffffff)"', svg, re.I) and (255, 255, 255) not in out:
        out.append((255, 255, 255))
    return out


def rasterize(svg_path: Path, px: int = 512) -> Image.Image:
    import cairosvg

    data = cairosvg.svg2png(url=str(svg_path), output_width=px)
    return Image.open(io.BytesIO(data)).convert("RGBA")


def _nearest(c, palette):
    return min(palette, key=lambda p: (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2)


def shrink_and_snap(img: Image.Image, box: int, palette, threshold: float, bg=(0, 0, 0)) -> Image.Image:
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    w, h = img.size
    side = max(w, h)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(img, ((side - w) // 2, (side - h) // 2))
    # premultiply so transparent pixels don't bleed their (often black) RGB into edges
    r, g, b, a = sq.split()
    pm = Image.merge("RGB", [Image.composite(ch, Image.new("L", sq.size, 0), a) for ch in (r, g, b)])
    small_rgb = pm.resize((box, box), Image.BOX)
    small_a = a.resize((box, box), Image.BOX)
    out = Image.new("RGB", (box, box), bg)
    px, pa, po = small_rgb.load(), small_a.load(), out.load()
    for y in range(box):
        for x in range(box):
            al = pa[x, y] / 255
            if al < threshold:
                continue
            c = tuple(min(255, int(v / al)) for v in px[x, y])
            po[x, y] = _nearest(c, palette) if palette else c
    return out


def tile(size: int, color, radius: int = 4) -> Image.Image:
    t = Image.new("RGB", (size, size), (0, 0, 0))
    ImageDraw.Draw(t).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=color)
    return t


def build_one(pkg: Path, rec: dict) -> Image.Image | None:
    icao = rec["icao"]
    t = {**DEFAULT, **TUNING.get(icao, {})}
    folder = pkg / "dist" / "airlines" / rec["slug"]
    svg = None
    for variant in t["variants"]:
        p = folder / f"{variant}.svg"
        if p.exists():
            svg = p
            break
    if svg is None:
        return None
    raster = rasterize(svg)
    if "variants" not in TUNING.get(icao, {}) and svg.stem == "icon":
        dark = folder / "icon-dark.svg"
        probe = shrink_and_snap(raster, SIZE - 2, svg_colors(svg.read_text()), t["threshold"])
        lit = [p for p in zip(*[iter(probe.tobytes())] * 3) if p != (0, 0, 0)]
        lum = sum(0.3 * r + 0.59 * g + 0.11 * b for r, g, b in lit) / max(1, len(lit))
        if lum < 55 and dark.exists():          # too dark to read on black LEDs
            svg, raster = dark, rasterize(dark)
    palette = [tuple(c) for c in t["palette"]] if t.get("palette") else svg_colors(svg.read_text())
    if t.get("drop_colors"):
        palette = [c for c in palette if c not in [tuple(x) for x in t["drop_colors"]]]
    palette = [c for c in palette if sum(c) > 40] or palette  # pure black is the background
    box = SIZE - 2 * t["pad"]
    if t.get("tile"):
        bg = tuple(t["tile"])
        art = shrink_and_snap(raster, box, palette, t["threshold"], bg=bg)
        out = tile(SIZE, bg, t.get("radius", 4))
        mask = Image.new("L", (box, box), 255)
        out.paste(art, (t["pad"], t["pad"]), mask)
        # re-round corners after pasting
        corner = tile(SIZE, (1, 1, 1), t.get("radius", 4))
        out = Image.composite(out, Image.new("RGB", out.size), corner.convert("L").point(lambda v: 255 if v else 0))
        return out
    art = shrink_and_snap(raster, box, palette, t["threshold"])
    out = Image.new("RGB", (SIZE, SIZE))
    out.paste(art, (t["pad"], t["pad"]))
    if t.get("round"):
        # clip to a rounded square (e.g. United's square blue globe tile)
        mask = Image.new("L", (SIZE, SIZE), 0)
        ImageDraw.Draw(mask).rounded_rectangle((t["pad"], t["pad"], SIZE - 1 - t["pad"], SIZE - 1 - t["pad"]),
                                               radius=t["round"], fill=255)
        out = Image.composite(out, Image.new("RGB", out.size), mask)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("package", type=Path, help="unpacked soaring-symbols npm package folder")
    ap.add_argument("--out", type=Path, default=REPO / "assets" / "logos")
    ap.add_argument("--only", default="", help="comma-separated ICAO codes")
    a = ap.parse_args()
    from handmade import HANDMADE, render_handmade

    a.out.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((a.package / "dist" / "airlines.json").read_text())
    only = {c.strip().upper() for c in a.only.split(",") if c.strip()}
    index: dict[str, dict] = {}
    built = 0
    for rec in catalog:
        icao = (rec.get("icao") or "").upper()
        if not icao or (only and icao not in only) or icao in index:
            continue                    # first catalog entry wins (e.g. Alaska over Hawaiian for ASA,
                                        # the passenger airline over its cargo arm)
        if TUNING.get(icao, {}).get("slug", rec["slug"]) != rec["slug"]:
            continue
        img = build_one(a.package, rec)
        if img is None:
            continue
        img.save(a.out / f"{icao}.png", optimize=True)
        index[icao] = {"name": rec["name"], "iata": rec.get("iata"), "source": "soaring-symbols"}
        built += 1
    for icao, spec in HANDMADE.items():
        if only and icao not in only:
            continue
        render_handmade(spec).save(a.out / f"{icao}.png", optimize=True)
        index[icao] = {"name": spec["name"], "iata": spec.get("iata"), "source": "handmade"}
        built += 1
    if not only:
        (a.out / "airlines.json").write_text(json.dumps(dict(sorted(index.items())), indent=1) + "\n")
    print(f"built {built} logos -> {a.out}")


if __name__ == "__main__":
    main()
