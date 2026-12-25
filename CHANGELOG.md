# Changelog

All significant changes. Format loosely follows Keep a Changelog.

## [Unreleased]

### Added / changed — 2026-12-25
- Optional airline allowlist `[tracking] airlines` (D-031); `list` still shows everything and marks
  what would be shown.
- Poll every 5 s and minimum 10 s on screen, so a closer flight takes over within ~15 s (D-032).
- Log line whenever data fails and the next try is delayed (back-off), to explain slow updates.
- Prefer the closest flight that has a route (D-033); route reasons tagged `[route:...]` in the log.
- Civil Air Patrol (CAP) hidden by default. adsb.lol key raises route lookups to 400/day.

### Fixed — 2026-12-11 (multi-leg routes)
- Flight numbers with several legs (e.g. PHX-ORD-MSN) now show only the leg being flown, chosen by
  climb/descent or heading near the connecting airport; hidden when unclear (D-030). `list` shows
  vertical rate and which leg was picked and why.

### Changed — 2026-12-11 (radius)
- Default tracking radius 15 mi (was 5; D-029, Scott). Idle-clock golden image updated.

### Changed — 2026-12-11 (routes)
- Second route source: adsb.lol route lookup when ADSBDB has none (D-028), cached and capped at
  150 lookups a day.
- Route direction check loosened (30° / 120°) so vectored ORD/MDW traffic keeps its route.
- `list` prints every in-range flight's route and why it is shown or hidden; the live log too.

### Fixed — 2026-12-11 (first live run)
- Route sanity check (D-010) now also checks direction: a database route is hidden when the aircraft
  is flying back toward the origin and away from the destination (Scott's first live run showed
  AAL985 heading NE toward O'Hare labelled ORD → AUS).
- TESTING.md: first live `list` run on the Pi recorded as passed (adsb.fi + ADSBDB).

### Changed — 2026-12-11 (data source)
- Position data now from adsb.fi, with adsb.lol as a quota-limited fallback (D-027). airplanes.live
  answered Scott's first live run with HTTP 403: it has been feeder-only since August 2026.
- HTTP 401/403 switches to the fallback immediately; `list` also tries the fallback.
- Optional `ADSBLOL_API_KEY` from `/etc/flightwall/secrets.env` (service `EnvironmentFile`).

### Added — 2026-12-11 (live flight data)
- `python -m flightwall run`: live display loop (airplanes.live, adsb.lol fallback after 3 failures,
  exponential back-off, degraded "no data" idle screen, night dimming); `list` prints nearby
  aircraft without the panels; `set-home` saves the home location to the git-ignored local config.
- Commercial flights only by default (D-025); filters for radius, altitude, ground, stale, category.
- Closest-aircraft selection with 20 s minimum dwell and 0.5 mi hysteresis; D-010 route sanity check.
- ADSBDB aircraft/airline/route lookups with an in-memory cache; airline names from the logo index
  when ADSBDB has none.
- systemd unit `deploy/systemd/flightwall.service` and `tools/pi/install-service.sh` (D-026).
- docs/LIVE_DATA.md; TESTING.md: Phase 3 display bring-up recorded as passed.

### Added — 2026-12-11 (first output on the real panels)
- `[matrix] port_panels` (D-024): configurable bonnet-port → panel mapping, default port 1 = center,
  2 = left, 3 = right; `MatrixDisplay` re-tiles the 192×64 frame accordingly.
- `flightwall.config`: TOML loader for the matrix settings.
- On-Pi test command `python -m flightwall.display.panel_test` (`ids`, `frame`, `samples`).
- WIRING.md: 3-panel bench wiring with inline blade fuses and Wago junctions; TESTING.md: bench result.

### Added — 2026-12-11 (airline logos)
- ~200 airline logos (32×32, LED-ready) in `assets/logos/`, built by `tools/logos/build_logos.py`
  from Soaring Symbols SVG icons, with per-airline tuning for carriers common over Naperville and
  17 hand-made tiles (Alaska, Spirit, JetBlue, SkyWest, Envoy, Republic, PSA, Endeavor, GoJet, Sun Country,
  FedEx, UPS, Atlas, Kalitta, ABX, ATI, ANA). Logo lookup by airline ICAO or callsign prefix;
  generic code badge remains the fallback (D-023). Golden images updated.

### Changed — 2026-12-11
- Layout A chosen as the primary flight screen (D-022); added a horizontal divider between the
  logo/flight block and the route row (route moved down 1 px). Golden images updated.

### Changed — 2026-12-10
- **Back to three panels, 192×64** (D-021, Scott: he ordered 3 panels; supersedes D-019). Renderer,
  simulator and CLI default to 3 panels; golden images re-rendered at 192×64; stats line and status
  use the larger 5×7 font when the width allows. Docs updated: topology `--led-parallel=3`, wiring
  (third fused branch, port 2 = center panel), power budget (15 A worst case; LRS-75-5 is 14 A, see
  HARDWARE.md §5), enclosure opening ≥ 590 × 210 mm.
- Added `tools/mockups/` — layout options B–D and a script that renders A–D side by side as LEDs.

### Added — 2026-12-09 (display simulator, Phase 4 start)
- `flightwall.render`: native 128×64 renderer (Pillow) with BDF bitmap fonts, pixel-art icons,
  `airport_board` and `night` themes, first standard flight layout and idle clock. Panel count
  drives the canvas width (D-019).
- `flightwall.display`: `MatrixDisplay` (rpi-rgb-led-matrix, re-tiles side-by-side frames for
  `--led-parallel`), `SimulatorDisplay`, `NullDisplay`.
- Display simulator (`python -m flightwall.sim`): LED-accurate PNGs with panel boundaries, ruler and
  physical size; models brightness, CIE1931 correction, PWM depth and smoked acrylic; HTML viewer
  with true-size calibration and auto-reload in `watch` mode.
- `models.py` (data classes, `None` = unknown), `status.py` (climb/cruise/descent), sample flights,
  generic airline badges (no trademarked logos committed).
- Tests: rendering golden images, data-honesty rules, simulator geometry, re-tiling, status (73 total).

### Verified — 2026-12-09
- Phase 2 complete: Raspberry Pi set up and `tools/pi/check-pi.sh` passed 16/16 on Scott's Pi (TESTING.md).

### Fixed — 2026-12-09
- Pi setup: rgbmatrix bindings failed to build (`Imaging.h` missing). setup-os.sh now installs `python3-pil`; install-dev.sh checks for the header, builds the venv with `--system-site-packages` (recreating an old one) and verifies Pillow is the system copy; check-pi.sh checks it too (D-020).

### Added — 2026-12-09 (Phase 2)
- docs/PI_SETUP.md: step-by-step Raspberry Pi setup from the Mac (Imager, SSH key, read-only deploy key).
- tools/pi/setup-os.sh: package updates, build tools, time zone, on-board audio off, CPU core 3 reserved for LED refresh.
- tools/pi/install-dev.sh: builds rpi-rgb-led-matrix (pinned at faa35bb, 2026-12-05) and its Python bindings into `.venv`, installs FlightWall, runs pytest.
- tools/pi/check-pi.sh: read-only Phase 2 health check.

### Changed — 2026-12-09
- **Display changed to two panels, 128×64** (D-019, Scott's decision): requirements, layout draft, topology (`--led-parallel=2`, port 3 spare), power budget (11 A worst case), PSU recommendation (Mean Well LRS-75-5), wiring diagram.
- HARDWARE.md: panel quantity (2), column driver FM6124EJ, row driver HX6016SPG, input buffer 74HC245.
- PROJECT_STATUS.md / DECISIONS.md: Mac chosen as primary dev computer (D-018).
- HARDWARE.md: WatangTech panel details from photo (board P3-64x64-2012-20B-1.2 QD, HUB75E with E on pin 8, 1/32 scan, 5 V 4-pin header, OUT connector, mounting inserts).

### Added — 2026-12-09
- Project foundation: repository layout, living documents, example configuration, `.gitignore`.
- `flightwall.geo`: haversine distance, initial bearing, compass labels, unit conversions,
  with 23 passing unit tests.
