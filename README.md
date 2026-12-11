# FlightWall

A wall-mounted, 192×64-pixel full-color LED display that shows the aircraft closest to home in
Naperville, IL: airline logo, flight number, route, aircraft type, altitude, speed, heading,
distance and climb/cruise/descent status. It runs on a Raspberry Pi 4 driving two 64×64 HUB75
panels through an Adafruit Triple LED Matrix Bonnet, using free internet ADS-B data.

> **Status:** Phase 1 (hardware verification and planning). No hardware has been tested yet.
> See [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md).

## Repository layout

```
flightwall/
├── README.md                  Overview and quick start (this file)
├── CHANGELOG.md
├── pyproject.toml             Python package + dependencies
├── config/
│   ├── flightwall.example.toml   Copy to flightwall.toml (git-ignored)
│   └── secrets.example.env       API keys template (real file never committed)
├── docs/                      Living project documents (status, requirements, hardware, ...)
├── src/flightwall/
│   ├── geo.py                 Distance / bearing / compass  [implemented + tested]
│   ├── models.py              Aircraft, AircraftInfo, Airline, Route, DisplayState  [implemented]
│   ├── status.py              Climb / cruise / descent classification  [implemented + tested]
│   ├── sim/                   Display simulator CLI + sample flights  [implemented + tested]
│   ├── config.py              Load + validate TOML config  [implemented + tested]
│   ├── app.py, __main__.py    Live loop: python -m flightwall list|run|set-home  [implemented + tested]
│   ├── providers/positions/   Live position feeds (adsb.fi, adsb.lol)  [implemented + tested]
│   ├── providers/metadata/    Aircraft / airline / route lookups (ADSBDB, memory cache)  [implemented + tested]
│   ├── selection.py           Commercial-only filter, closest aircraft, dwell + hysteresis  [implemented + tested]
│   ├── render/                Pillow renderer: layouts, themes, bitmap fonts, icons  [first layout]
│   ├── display/               Output sinks: LED matrix, simulator (PNG/HTML), null  [implemented]
│   ├── logos/                 Airline logo lookup by ICAO code
│   ├── storage/               SQLite flight history, API usage stats
│   ├── system/                Health checks, watchdog, temperature, uptime
│   └── web/                   FastAPI control panel (LAN only)
├── assets/                    Bitmap fonts, airline logos (64×64 / 32×32 pixel art)
├── tests/                     pytest suite + recorded API fixtures
├── tools/                     Simulator CLI, fixture recorder, logo converter
└── deploy/                    systemd units, install script, OS tuning notes
```

## Quick start (development computer, no hardware needed)

```bash
git clone <repo-url> flightwall && cd flightwall
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m flightwall set-home "41.75, -88.15"   # your coordinates -> config/flightwall.toml (git-ignored)
python -m flightwall list                       # aircraft near you right now
```

### Display simulator

Preview the LED graphics on your Mac before anything touches the panels. The simulator uses the
exact same rendering code as the Pi, so what you see is what the panels get.

```bash
python -m flightwall.sim render --open          # every sample flight -> sim-out/index.html
python -m flightwall.sim watch --open           # re-renders each time you save a file
python -m flightwall.sim render --sample united_climb --brightness 40 --acrylic 0.5
python -m flightwall.sim list                   # sample flight ids
python tools/mockups/make_mockups.py            # layout options A-D side by side (sim-out/mockups)
```

The viewer shows each frame as real LEDs at 3 mm pitch with panel boundaries, a millimetre ruler
and the physical size (576 × 192 mm). **True size** mode draws it at real-world size after a
one-time calibration against a credit card. Tick **raw frames** to see the 192×64 image itself.
Sample flights live in `src/flightwall/sim/sample_flights.json` (invented data, clearly marked).

Raspberry Pi setup: follow [docs/PI_SETUP.md](docs/PI_SETUP.md) (scripts in `tools/pi/`).
Live flights on the panels: [docs/LIVE_DATA.md](docs/LIVE_DATA.md).

## Data sources

Aircraft positions: [adsb.fi](https://adsb.fi) open data (personal, non-commercial use), with
[adsb.lol](https://adsb.lol) (ODbL 1.0) as fallback. Aircraft and route details: [ADSBDB](https://www.adsbdb.com).

## Documents

| Document | Purpose |
|---|---|
| [PROJECT_STATUS](docs/PROJECT_STATUS.md) | Progress, roadmap, next steps |
| [REQUIREMENTS](docs/REQUIREMENTS.md) | Functional and non-functional requirements |
| [HARDWARE](docs/HARDWARE.md) | Inventory, compatibility, purchases |
| [PI_SETUP](docs/PI_SETUP.md) | Step-by-step Raspberry Pi setup (Phase 2) |
| [LIVE_DATA](docs/LIVE_DATA.md) | Home location, live run, background service (Phase 5) |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Software and hardware architecture |
| [WIRING](docs/WIRING.md) | Wiring diagrams and electrical specs |
| [DECISIONS](docs/DECISIONS.md) | Design decisions and rationale |
| [TESTING](docs/TESTING.md) | Test procedures, results, acceptance criteria |
| [BACKLOG](docs/BACKLOG.md) | Outstanding tasks and enhancements |
| [TROUBLESHOOTING](docs/TROUBLESHOOTING.md) | Known issues and fixes |
| [CHANGELOG](CHANGELOG.md) | Significant changes |

### Status labels used throughout the docs

`CONFIRMED` verified fact · `DECISION` agreed design choice · `ASSUMPTION` believed but unverified ·
`PROPOSED` recommendation awaiting approval · `OPEN` unresolved question · `TESTED` implemented and verified
