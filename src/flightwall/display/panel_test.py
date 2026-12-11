"""On-Pi panel test. Run with sudo (the matrix library needs GPIO access):

    sudo .venv/bin/python -m flightwall.display.panel_test ids        # big L / C / R per panel
    sudo .venv/bin/python -m flightwall.display.panel_test frame      # Layout A sample flight
    sudo .venv/bin/python -m flightwall.display.panel_test samples    # cycle all sample flights
    ... --seconds 30 --brightness 40 --sample southwest_descent

Stop with Ctrl+C. Matrix settings (port order, slowdown, ...) come from flightwall.toml
(see flightwall.config); --port-panels overrides the port order for a quick experiment.
"""
from __future__ import annotations

import argparse
import signal
import time
from dataclasses import replace
from datetime import datetime

from PIL import Image, ImageDraw

from ..config import load_config
from ..render import render_frame
from ..render.bdf import load_font
from ..sim.samples import load_samples
from .matrix import port_for_panel

PANEL_COLORS = [(255, 40, 40), (40, 220, 60), (60, 120, 255), (255, 200, 0)]


def panel_id_frame(panels: int, port_panels) -> Image.Image:
    """Each panel: colored border, a big letter (L/C/R), its bonnet port and x range."""
    letters = {1: ["C"], 2: ["L", "R"], 3: ["L", "C", "R"]}.get(panels) or [str(i + 1) for i in range(panels)]
    big, small = load_font("7x13B"), load_font("4x6")
    img = Image.new("RGB", (64 * panels, 64))
    d = ImageDraw.Draw(img)
    for i in range(panels):
        x0, color = i * 64, PANEL_COLORS[i % len(PANEL_COLORS)]
        d.rectangle((x0, 0, x0 + 63, 63), outline=color)
        glyph = Image.new("RGB", (big.text_width(letters[i]), big.height))
        big.draw(glyph, (0, 0), letters[i], color)
        glyph = glyph.resize((glyph.width * 3, glyph.height * 3), Image.NEAREST)   # test pattern only
        img.paste(glyph, (x0 + (64 - glyph.width) // 2, 2))
        label = f"PORT {port_for_panel(i + 1, port_panels)}"
        small.draw(img, (x0 + (64 - small.text_width(label)) // 2, 50), label, (255, 255, 255))
        rng = f"x {x0}-{x0 + 63}"
        small.draw(img, (x0 + (64 - small.text_width(rng)) // 2, 57), rng, (120, 120, 120))
    return img


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="flightwall.display.panel_test")
    p.add_argument("mode", choices=["ids", "frame", "samples"], nargs="?", default="ids")
    p.add_argument("--sample", default="united_climb", help="sample id for 'frame' mode")
    p.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = until Ctrl+C)")
    p.add_argument("--interval", type=float, default=6, help="seconds per sample in 'samples' mode")
    p.add_argument("--brightness", type=int, help="override brightness percent")
    p.add_argument("--port-panels", help="override port order, e.g. 2,1,3 (panel driven by port 1,2,3)")
    a = p.parse_args(argv)

    cfg = load_config()
    m = cfg.matrix
    if a.brightness is not None:
        m = replace(m, brightness=a.brightness)
    if a.port_panels:
        m = replace(m, port_panels=tuple(int(x) for x in a.port_panels.split(",")))
    print(f"config: {cfg.path or 'built-in defaults'}")
    print(f"panels={m.parallel} port_panels={list(m.port_panels)} (port 1,2,3 -> panel; 1=left) "
          f"slowdown={m.gpio_slowdown} brightness={m.brightness}%")

    # Render every frame BEFORE starting the matrix (it drops root privileges after start-up).
    samples = load_samples()
    if a.mode == "ids":
        frames = [("panel ids", panel_id_frame(m.parallel, m.port_panels))]
    elif a.mode == "frame":
        if a.sample not in samples:
            raise SystemExit(f"unknown sample {a.sample!r}; choose from: {', '.join(samples)}")
        frames = [(a.sample, render_frame(samples[a.sample], panels=m.parallel))]
    else:
        frames = [(k, render_frame(v, panels=m.parallel)) for k, v in samples.items()]
        frames.append(("idle clock", render_frame(None, panels=m.parallel, now=datetime.now())))

    from .matrix import MatrixDisplay

    disp = MatrixDisplay(m)
    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    t_end = time.monotonic() + a.seconds if a.seconds else None
    print("showing - press Ctrl+C to stop")
    try:
        i = 0
        while not stop:
            name, frame = frames[i % len(frames)]
            disp.show(frame)
            print(f"  {name}")
            t_next = time.monotonic() + (a.interval if len(frames) > 1 else 3600)
            while not stop and time.monotonic() < t_next and (t_end is None or time.monotonic() < t_end):
                time.sleep(0.1)
            if t_end is not None and time.monotonic() >= t_end:
                break
            i += 1
    finally:
        disp.close()
        print("cleared")


if __name__ == "__main__":
    main()
