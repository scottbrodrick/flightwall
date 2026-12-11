# Design decisions

Each entry: status (DECISION = agreed / PROPOSED = awaiting Scott), date, rationale.
Requirements from Scott's spec are recorded as DECISION. Changes to them must be proposed, never silent.

| ID | Decision | Status | Date | Rationale |
|---|---|---|---|---|
| D-001 | Three 64×64 panels in one row, 192×64 total (reinstated by D-021); Pi 4 + Adafruit Triple Bonnet; internet ADS-B (no antenna); Wi-Fi; one external cord; ready-made enclosure; no 3D printing; matte black + smoked acrylic; 24/7 | DECISION | 2026-12-09 | Scott's spec §2 |
| D-002 | Home location: Naperville, IL (America/Chicago). Exact coordinates kept in local config, not committed | DECISION | 2026-12-09 | Scott's correction; home coordinates are private |
| D-003 | Pi powered by its own USB-C adapter until panels/electronics are tested | DECISION | 2026-12-09 | Spec §10 |
| D-004 | Panel topology: one panel per bonnet port (ports 1, 2, 3), `--led-parallel=3`, `--led-chain=1` (updated for D-021) | PROPOSED | 2026-12-09 | Highest refresh rate; each port drives only 64×64; matches Adafruit's guidance. The library stacks parallel chains vertically (64×192 canvas); software re-tiles the 192×64 frame — no physical rotation needed |
| D-005 | Raspberry Pi OS Lite 64-bit, current stable release, + rpi-rgb-led-matrix built from source with Python bindings | PROPOSED | 2026-12-09 | Matches spec; the bonnet's Pi 4 path is rpi-rgb-led-matrix (Piomatter is Pi 5 only) |
| D-006 | Two processes / two systemd services: `flightwall-core` (data, selection, rendering, LED driver; runs as root because the matrix library needs GPIO timing, then drops privileges) and `flightwall-web` (FastAPI, unprivileged) sharing state via SQLite + a small state file in RAM | PROPOSED | 2026-12-09 | A web-UI crash or heavy request can't stutter the display; the internet-facing-ish part never runs as root |
| D-007 | Single-cord power architecture: choose between internal Mean Well PSU (A), external listed 5 V adapter (B), or 12/24 V adapter + DC-DC (C) | OPEN | 2026-12-09 | Needs measured current (Phase 3) and Scott's view on mains wiring |
| D-008 | Position data: airplanes.live primary, adsb.lol fallback, polled every 8 s via point/radius query | PROPOSED | 2026-12-09 | Free, no key, ~1 req/s limit leaves large margin, community-fed unfiltered data incl. military; see ARCHITECTURE §4 |
| D-009 | Metadata: ADSBDB (aircraft by ICAO hex, route by callsign), cached in SQLite (aircraft 30 days, routes 24 h, negative results 6 h) | PROPOSED | 2026-12-09 | Free, no key; static data changes rarely |
| D-010 | Routes from callsign databases are displayed but labelled internally as "database route"; if the route's airports don't fit the aircraft's position/track they are hidden rather than shown | PROPOSED | 2026-12-09 | Callsign→route databases are crowd-sourced and sometimes wrong; spec forbids fabricating |
| D-011 | FlightAware AeroAPI not used initially; possible later upgrade for verified routes, within its free personal-tier monthly credit only after discussion | PROPOSED | 2026-12-09 | Spec: no paid subscription without discussion |
| D-012 | FastAPI (not Flask) for the web UI; plain HTML/CSS/vanilla JS front end, no build step | PROPOSED | 2026-12-09 | Pydantic validation reused for config; async endpoints for live preview; no Node toolchain |
| D-013 | Config in TOML (`/etc/flightwall/flightwall.toml`), secrets in `/etc/flightwall/secrets.env` (mode 600) loaded via systemd `EnvironmentFile` | PROPOSED | 2026-12-09 | Readable, stdlib parser; secrets never in git |
| D-014 | Rendering at native 192×64 with bitmap (BDF) fonts and hand-made pixel-art logos/icons; no anti-aliased scaling | PROPOSED | 2026-12-09 | Spec §4 |
| D-015 | One renderer feeds both the physical matrix and the simulator (same `Image` frame) | PROPOSED | 2026-12-09 | Simulator is then pixel-exact by construction |
| D-016 | SD-card protection: journald in RAM (`Storage=volatile`), SQLite WAL with batched writes, app state in `/run`; optional read-only overlay FS in Phase 8 | PROPOSED | 2026-12-09 | Spec §9 SD-wear requirement |
| D-017 | HTTP client: `requests` with explicit timeouts and exponential back-off; no other network libraries | PROPOSED | 2026-12-09 | Minimal dependencies |
| D-018 | Primary development computer: Scott's Mac (portable); PC remains a fallback | DECISION | 2026-12-09 | Scott's preference; toolchain is cross-platform |
| D-019 | ~~**Two panels, 128×64 display**~~ (superseded by D-021 on 2026-12-10). Panel count is a config value so a third panel can be added later without code changes | DECISION (Scott) | 2026-12-09 | Scott has 2 panels and chose not to buy a third |
| D-020 | On the Pi, Pillow comes from Debian's `python3-pil` and the project venv is created with `--system-site-packages`; Pillow is never pip-installed into it | DECISION | 2026-12-09 | The rgbmatrix Python binding compiles against Pillow's internal C header `Imaging.h` (shipped only by `python3-pil`) and reads Pillow's image struct at run time, so build-time and run-time Pillow must be the same copy. Found when the first build on the Pi failed with `Imaging.h: No such file` |
| D-021 | **Three panels, 192×64 display** (supersedes D-019; back to the original spec). One panel per bonnet port, `--led-parallel=3`. Software defaults, simulator and golden images are 192×64; panel count stays configurable | DECISION (Scott) | 2026-12-10 | Scott confirmed he ordered 3 panels |
| D-022 | Primary flight layout = **Option A** (logo + flight block on top, route row, stats row) with a horizontal divider between the flight block and the route row, as in Option B | DECISION (Scott) | 2026-12-11 | Scott picked A and asked for B's horizontal lines; options B–D stay in `tools/mockups/` for reference |
