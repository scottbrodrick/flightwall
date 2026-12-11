"""FlightWall display simulator CLI.

    python -m flightwall.sim render            # all sample flights -> sim-out/, then open index.html
    python -m flightwall.sim render --sample united_climb --brightness 40 --acrylic 0.5
    python -m flightwall.sim watch --open      # re-render whenever you save a file under src/ or assets/
    python -m flightwall.sim list              # sample ids

Outputs (in --out, default ./sim-out):
    <id>.png        simulated panels: LEDs, panel seams, ruler, physical size
    <id>.raw.png    the exact 192×64 frame sent to the matrix (1 file px = 1 LED)
    index.html      viewer: every sample, true-size mode with screen calibration, auto-reload
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from ..display.simulator import SimConfig, save_simulation
from ..render import render_frame
from .samples import load_samples

IDLE_ID = "idle_clock"


def _cfg(a: argparse.Namespace) -> SimConfig:
    return SimConfig(panels=a.panels, pitch_mm=a.pitch, brightness=a.brightness, pwm_bits=a.pwm_bits,
                     acrylic_transmission=a.acrylic, seam_gap_mm=a.seam_gap, px_per_mm=a.px_per_mm,
                     show_boundaries=not a.no_boundaries, glow=not a.no_glow)


def cmd_render(a: argparse.Namespace) -> Path:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = _cfg(a)
    samples = load_samples()
    states: dict = dict(samples)
    states[IDLE_ID] = None
    if a.sample != "all":
        if a.sample not in states:
            sys.exit(f"unknown sample {a.sample!r}; try: {', '.join(states)}")
        states = {a.sample: states[a.sample]}
    entries = []
    for sid, state in states.items():
        frame = render_frame(state, panels=a.panels, theme=a.theme, now=datetime.now(), radius_mi=a.radius)
        frame.save(out / f"{sid}.raw.png")
        save_simulation(frame, out / f"{sid}.png", cfg, title=f"FlightWall simulator  -  {sid}")
        entries.append(sid)
    _write_index(out, entries, cfg)
    print(f"rendered {len(entries)} frame(s) -> {out.resolve()}/index.html")
    return out / "index.html"


def _write_index(out: Path, ids: list[str], cfg: SimConfig) -> None:
    (out / "stamp.js").write_text(f"window.SIM_STAMP={time.time()!r};\n")
    page = _INDEX.replace("__IDS__", json.dumps(ids)).replace("__W_MM__", f"{cfg.width_mm:.2f}")
    page = page.replace("__SPEC__", html.escape(f"{cfg.width_px}×{cfg.height_px} px · {cfg.panels} panels · "
                                                f"{cfg.width_mm:.0f}×{cfg.height_mm:.0f} mm"))
    (out / "index.html").write_text(page)


def _snapshot(paths: list[Path]) -> float:
    latest = 0.0
    for root in paths:
        for p in root.rglob("*"):
            if p.suffix in {".py", ".bdf", ".png", ".json", ".toml"} and p.is_file():
                latest = max(latest, p.stat().st_mtime)
    return latest


def cmd_watch(a: argparse.Namespace) -> None:
    """Re-render in a fresh process whenever source files change (so edits are always picked up)."""
    repo = Path(__file__).resolve().parents[3]
    roots = [repo / "src", repo / "assets"]
    argv = [sys.executable, "-m", "flightwall.sim", "render"] + [x for x in sys.argv[2:] if x != "--open"]
    last = -1.0
    opened = False
    print("watching src/ and assets/ - edit and save a file to re-render. Ctrl+C to stop.")
    try:
        while True:
            snap = _snapshot(roots)
            if snap != last:
                last = snap
                r = subprocess.run(argv, env={**os.environ, "PYTHONPATH": str(repo / "src")})
                if r.returncode == 0 and a.open and not opened:
                    webbrowser.open((Path(a.out) / "index.html").resolve().as_uri())
                    opened = True
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="flightwall.sim", description="FlightWall LED display simulator")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("render", "watch"):
        s = sub.add_parser(name)
        s.add_argument("--sample", default="all", help="sample id, or 'all' (default)")
        s.add_argument("--out", default="sim-out", help="output folder (default: sim-out)")
        s.add_argument("--panels", type=int, default=3)
        s.add_argument("--pitch", type=float, default=3.0, help="LED pitch in mm (P3 = 3.0)")
        s.add_argument("--brightness", type=int, default=100, help="percent, as --led-brightness")
        s.add_argument("--pwm-bits", type=int, default=11)
        s.add_argument("--acrylic", type=float, default=1.0, help="front-panel light transmission 0-1")
        s.add_argument("--seam-gap", type=float, default=0.0, help="extra gap between panels, mm")
        s.add_argument("--px-per-mm", type=float, default=4.0, help="output image resolution")
        s.add_argument("--theme", default="airport_board")
        s.add_argument("--radius", type=float, default=15.0, help="tracking radius shown on idle screen")
        s.add_argument("--no-boundaries", action="store_true", help="hide panel boundary marks")
        s.add_argument("--no-glow", action="store_true")
        s.add_argument("--open", action="store_true", help="open the viewer in your browser")
    sub.add_parser("list")
    a = p.parse_args(argv)
    if a.cmd == "list":
        for sid in [*load_samples(), IDLE_ID]:
            print(sid)
    elif a.cmd == "render":
        index = cmd_render(a)
        if a.open:
            webbrowser.open(index.resolve().as_uri())
    else:
        cmd_watch(a)


_INDEX = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>FlightWall simulator</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
 body{background:#111114;color:#ccc;font:14px -apple-system,system-ui,sans-serif;margin:16px}
 header{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
 h1{font-size:18px;margin:0;color:#eee} .spec{color:#888}
 button,select{background:#222;color:#ddd;border:1px solid #444;border-radius:6px;padding:4px 10px}
 .card{margin:0 0 22px} .card h2{font-size:13px;color:#999;margin:0 0 4px;font-weight:500}
 .card img{display:block;max-width:100%;image-rendering:auto}
 body.true .card img{max-width:none}
 #cal{display:none;margin:10px 0;padding:10px;border:1px dashed #555}
 #card{width:85.6mm;height:53.98mm;background:#355;border-radius:3mm}
 .raw img{image-rendering:pixelated;width:512px}
</style></head><body>
<header><h1>FlightWall simulator</h1><span class="spec">__SPEC__</span>
 <label>Show <select id="pick"><option value="*">all samples</option></select></label>
 <button id="tsz">True size: off</button><button id="calb">Calibrate screen</button>
 <label><input type="checkbox" id="raw"> raw frames</label>
 <span class="spec" id="upd"></span></header>
<div id="cal">Hold a credit card against the screen and drag until the blue card matches it exactly.
 <input type="range" id="calr" min="50" max="200" step="0.5" style="width:300px"> <span id="calv"></span>
 <div id="card"></div></div>
<main id="main"></main>
<script src="stamp.js"></script>
<script>
const IDS=__IDS__, W_MM=__W_MM__;
const main=document.getElementById('main'), pick=document.getElementById('pick');
IDS.forEach(id=>{const o=document.createElement('option');o.value=o.textContent=id;pick.appendChild(o)});
let trueSize=false, scale=parseFloat(localStorage.fwCal||'100');
function build(){
  main.innerHTML='';
  const raw=document.getElementById('raw').checked;
  IDS.filter(id=>pick.value==='*'||pick.value===id).forEach(id=>{
    const c=document.createElement('div');c.className='card'+(raw?' raw':'');
    c.innerHTML=`<h2>${id}</h2><img data-src="${id}${raw?'.raw':''}.png">`;main.appendChild(c)});
  reload(); size();
}
function reload(){document.querySelectorAll('img[data-src]').forEach(i=>i.src=i.dataset.src+'?t='+Date.now());
  document.getElementById('upd').textContent='rendered '+new Date((window.SIM_STAMP||0)*1000).toLocaleTimeString()}
function size(){document.body.classList.toggle('true',trueSize);
  document.querySelectorAll('.card:not(.raw) img').forEach(img=>{
    if(!trueSize){img.style.width='';return}
    const go=()=>{ // LED area is image width minus 70 px of margins; scale so it spans W_MM real mm
      const k=(W_MM*scale/100)/(img.naturalWidth-70); img.style.width=(img.naturalWidth*k)+'mm'};
    img.complete&&img.naturalWidth?go():img.onload=go;})}
document.getElementById('tsz').onclick=e=>{trueSize=!trueSize;e.target.textContent='True size: '+(trueSize?'on':'off');size()};
document.getElementById('calb').onclick=()=>{const c=document.getElementById('cal');c.style.display=c.style.display==='block'?'none':'block'};
const calr=document.getElementById('calr'),card=document.getElementById('card');
function applyCal(){card.style.width=(85.6*scale/100)+'mm';card.style.height=(53.98*scale/100)+'mm';
  document.getElementById('calv').textContent=scale+'%';calr.value=scale}
calr.oninput=()=>{scale=parseFloat(calr.value);localStorage.fwCal=scale;applyCal();size()};
pick.onchange=build;document.getElementById('raw').onchange=build;
applyCal();build();
// auto-reload when `watch` re-renders (stamp.js changes)
let last=window.SIM_STAMP;setInterval(()=>{const s=document.createElement('script');
  s.src='stamp.js?t='+Date.now();s.onload=()=>{if(window.SIM_STAMP!==last){last=window.SIM_STAMP;reload()}s.remove()};
  document.head.appendChild(s)},1500);
</script></body></html>
"""

if __name__ == "__main__":
    main()
