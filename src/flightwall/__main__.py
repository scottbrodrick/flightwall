"""FlightWall command line.

    python -m flightwall set-home "41.75081, -88.15349"   # save home location (local file only)
    python -m flightwall list                 # fetch once, print nearby aircraft (no sudo, no panels)
    python -m flightwall run --png out.png    # live loop, writes simulator PNGs (any computer)
    sudo .venv/bin/python -m flightwall run   # live loop on the LED panels (the systemd service)

Settings come from flightwall.toml (see flightwall.config for the search order).
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import app
from .config import REPO, Config, LocationConfig, load_config
from .geo import compass_point, miles_to_nm
from .providers import ProviderError
from .providers.metadata.adsblol_routes import AdsblolRouteClient
from .providers.metadata.adsbdb import AdsbdbClient
from .providers.positions import make_provider
from .render import render_frame
from .render.layouts import aircraft_label, operator_label, stats_fields
from .selection import candidates, route_verdict


def _location_line(cfg: Config) -> str:
    where = f"{cfg.location.latitude:.4f}, {cfg.location.longitude:.4f}"
    if cfg.is_placeholder_location:
        return f"location: {where}  ** PLACEHOLDER (central Naperville) - set your home in the config **"
    return f"location: {where} (from {cfg.path})"


LOCAL_CONFIG = REPO / "config" / "flightwall.toml"
EXAMPLE_CONFIG = REPO / "config" / "flightwall.example.toml"


def parse_coords(text: str) -> tuple[float, float]:
    """Accepts what Google Maps copies: "41.75081, -88.15349" (comma and/or spaces)."""
    parts = text.replace(",", " ").split()
    if len(parts) != 2:
        raise ValueError("expected two numbers: latitude, longitude")
    lat, lon = float(parts[0]), float(parts[1])
    LocationConfig(lat, lon)          # validates the range
    if lat < 0 < lon:
        raise ValueError("these look swapped or are outside North America (latitude first, then longitude)")
    return lat, lon


def set_home(path: Path, lat: float, lon: float) -> None:
    """Write the location into the local, git-ignored config (created from the example if missing)."""
    text = path.read_text() if path.exists() else EXAMPLE_CONFIG.read_text()
    out, section, done = [], None, set()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            section = stripped
        key = stripped.split("=", 1)[0].strip() if "=" in stripped and not stripped.startswith("#") else None
        if section == "[location]" and key in ("latitude", "longitude"):
            line = f"{key} = {lat:.5f}" if key == "latitude" else f"{key} = {lon:.5f}"
            done.add(key)
        out.append(line)
    if done != {"latitude", "longitude"}:
        raise SystemExit(f"could not find latitude/longitude under [location] in {path}")
    path.write_text("\n".join(out) + "\n")


def cmd_set_home(args) -> int:
    try:
        lat, lon = parse_coords(" ".join(args.coords))
    except ValueError as e:
        print(f"ERROR: {e}")
        return 2
    path = args.config or LOCAL_CONFIG
    set_home(path, lat, lon)
    cfg = load_config(path)
    print(f"Saved home location {cfg.location.latitude:.5f}, {cfg.location.longitude:.5f} to {path}")
    print("This file is private: git ignores it, so it is never uploaded to GitHub.")
    return 0


def cmd_list(cfg: Config, args) -> int:
    print(f"config:   {cfg.path or 'built-in defaults'}")
    print(_location_line(cfg))
    t = cfg.tracking
    nm = miles_to_nm(t.radius_miles) + 1
    p = cfg.providers
    names = [args.provider] if args.provider else [n for n in (p.position, p.position_fallback) if n]
    aircraft = None
    for name in dict.fromkeys(names):
        provider = make_provider(name, p.request_timeout_seconds)
        try:
            aircraft = provider.fetch(cfg.location.latitude, cfg.location.longitude, nm)
            break
        except ProviderError as e:
            print(f"ERROR: {e}")
    if aircraft is None:
        return 1
    loc = cfg.location
    wide = replace(t, radius_miles=t.radius_miles + 1, include_ground=True, min_altitude_ft=-2000,
                   max_altitude_ft=10**6, categories=(), include_military=True, commercial_only=False, airlines=(),
                   exclude_airlines=(),
                   stale_after_seconds=10**6)
    shown = {c.aircraft.hex for c in candidates(aircraft, loc.latitude, loc.longitude, t)}
    rows = candidates(aircraft, loc.latitude, loc.longitude, wide)
    print(f"{provider.name}: {len(aircraft)} aircraft returned; {len(shown)} pass the filters "
          f"(radius {t.radius_miles:g} mi)\n")
    print(f"  {'':1} {'IDENT':8} {'HEX':6} {'TYPE':5} {'DIST':>7} {'DIR':3} {'ALT':>8} {'SPD':>5} {'AGE':>4}")
    for c in rows:
        a = c.aircraft
        alt = "ground" if a.on_ground else (f"{a.altitude_ft:,}" if a.altitude_ft is not None else "?")
        spd = f"{a.ground_speed_kt:.0f}" if a.ground_speed_kt is not None else "?"
        age = f"{a.seen_pos_s:.0f}s" if a.seen_pos_s is not None else "?"
        mark = "*" if a.hex in shown else " "
        print(f"  {mark} {(a.callsign or a.registration or '-'):8} {a.hex:6} {(a.type_code or '-'):5} "
              f"{c.distance_mi:6.1f}mi {compass_point(c.bearing_deg):3} {alt:>8} {spd:>5} {age:>4}")
    print("\n  * = passes the filters and could be shown")
    best = [c for c in rows if c.aircraft.hex in shown]
    if not best:
        print("\nNothing to show right now: the panels would show the clock.")
        return 0
    md = None
    if not args.no_metadata:
        timeout = cfg.providers.request_timeout_seconds
        adsbdb, routes = AdsbdbClient(timeout), AdsblolRouteClient(timeout)
        print("\nRoutes (databases: ADSBDB, then adsb.lol):")
        for i, c in enumerate(best):
            m = None
            try:
                m = adsbdb.lookup(c.aircraft.hex, c.aircraft.callsign)
            except ProviderError as e:
                print(f"  {c.aircraft.callsign:8} ADSBDB failed: {e}")
            m = app.with_second_route(m, c, routes)
            shown, why = route_verdict(c.aircraft, m.route, m.route_coords, m.route_stops)
            r = shown or m.route
            codes = "-"
            if r:
                codes = f"{(r.origin and (r.origin.iata or r.origin.icao)) or '?'} -> " \
                        f"{(r.destination and (r.destination.iata or r.destination.icao)) or '?'}"
            src = f" [{m.route_source}]" if m.route_source else ""
            vs = c.aircraft.vertical_rate_fpm
            trk = (f"track {c.aircraft.track_deg:03.0f}" if c.aircraft.track_deg is not None else "track ?") + \
                  (f" {vs:+d}fpm" if vs is not None else "")
            print(f"  {c.aircraft.callsign:8} {codes:12} {trk:19}  {why}{src}")
            if i == 0:
                md = m
    s = app.build_state(best[0], md)
    route = "hidden or unknown"
    if s.route:
        route = f"{s.route.origin.iata or s.route.origin.icao} -> {s.route.destination.iata or s.route.destination.icao}"
    print(f"\nWould show: {s.ident or s.aircraft.hex}  |  {operator_label(s) or '-'}  |  "
          f"{aircraft_label(s) or '-'}  |  route {route}")
    print("  " + "  ".join(f or "--" for f in stats_fields(s)))
    if args.png:
        render_frame(s, panels=cfg.matrix.parallel, theme=cfg.display.theme).save(args.png)
        print(f"  frame saved to {args.png}")
    return 0


def cmd_run(cfg: Config, args) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
                        if sys.stdout.isatty() else "%(levelname)s %(message)s")
    log = app.log
    log.info("config %s", cfg.path or "built-in defaults")
    log.info(_location_line(cfg))
    tz = ZoneInfo(cfg.location.timezone)
    p = cfg.providers
    primary = make_provider(p.position, p.request_timeout_seconds)
    fallback = make_provider(p.position_fallback, p.request_timeout_seconds) \
        if p.position_fallback and p.position_fallback != p.position else None
    routes = AdsblolRouteClient(p.request_timeout_seconds)
    tracker = app.Tracker(cfg, primary, fallback, AdsbdbClient(p.request_timeout_seconds), routes=routes)
    # Never log the key itself.
    log.info("adsb.lol key: %s (route lookups up to %d/day)",
             "set" if os.environ.get("ADSBLOL_API_KEY", "").strip() else "not set", routes.daily_cap)

    panels = cfg.matrix.parallel
    # Warm up everything that reads files (fonts, logos, the requests library) before the matrix starts.
    render_frame(None, panels=panels, theme=cfg.display.theme)
    import requests  # noqa: F401

    if args.png:
        from .display.simulator import SimulatorDisplay

        disp = SimulatorDisplay(Path(args.png))
        log.info("writing simulator frames to %s", args.png)
    else:
        from .display.matrix import MatrixDisplay

        # Keep root (D-025): logos and fonts are read lazily from the repo in the user's home
        # folder, which the library's unprivileged "daemon" user cannot read.
        disp = MatrixDisplay(replace(cfg.matrix, drop_privileges=False))
    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    last_key = None
    brightness = None
    try:
        while not stop:
            if tracker.due():
                tracker.poll()
            now = datetime.now(tz)
            b = app.brightness_for(cfg, now)
            if b != brightness:
                disp.set_brightness(b)
                brightness, last_key = b, None
                log.info("brightness %d%%", b)
            state = tracker.state
            msg = "NO DATA - CHECKING CONNECTION" if state is None and tracker.degraded else None
            key = (id(state), now.strftime("%H:%M"), msg)
            if key != last_key:
                disp.show(render_frame(state, panels=panels, theme=cfg.display.theme, now=now.replace(tzinfo=None),
                                       radius_mi=cfg.tracking.radius_miles, message=msg))
                last_key = key
            if args.once:
                break
            time.sleep(0.25)
    finally:
        disp.close()
        log.info("stopped")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m flightwall", description="FlightWall live display")
    ap.add_argument("--config", type=Path, help="config file (default: search order in flightwall.config)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("list", help="fetch once and print nearby aircraft (no panels needed)")
    pl.add_argument("--provider", help="adsb_fi, adsb_lol or airplanes_live (default: config, then its fallback)")
    pl.add_argument("--no-metadata", action="store_true", help="skip the ADSBDB lookup")
    pl.add_argument("--png", help="also save the frame that would be shown")
    ph = sub.add_parser("set-home", help='save your home coordinates, e.g. set-home "41.75081, -88.15349"')
    ph.add_argument("coords", nargs="+", help="latitude, longitude as copied from Google Maps")
    pr = sub.add_parser("run", help="live loop on the panels (needs sudo) or to a PNG")
    pr.add_argument("--png", help="write simulator frames to this PNG instead of the panels")
    pr.add_argument("--once", action="store_true", help="one poll and one frame, then exit")
    args = ap.parse_args(argv)
    if args.cmd == "set-home":
        return cmd_set_home(args)
    cfg = load_config(args.config)
    return cmd_list(cfg, args) if args.cmd == "list" else cmd_run(cfg, args)


if __name__ == "__main__":
    sys.exit(main())
