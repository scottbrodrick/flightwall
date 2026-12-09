# FlightWall

A wall-mounted, 128×64-pixel full-color LED display that shows the aircraft closest to home in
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
├── src/flightwall/            (only geo.py exists so far; the rest is the planned layout)
│   ├── geo.py                 Distance / bearing / compass  [implemented + tested]
│   ├── models.py              Aircraft, FlightInfo, DisplayFrame data classes
│   ├── config.py              Load + validate TOML config
│   ├── providers/positions/   Live position feeds (airplanes.live, adsb.lol, OpenSky)
│   ├── providers/metadata/    Route / aircraft / airline lookups (ADSBDB, ...)
│   ├── selection.py           Closest-eligible-aircraft logic with hysteresis
│   ├── cache.py               TTL cache for static metadata (memory + SQLite)
│   ├── render/                Pillow renderer: layouts, themes, bitmap fonts, icons
│   ├── display/               Output sinks: LED matrix, simulator (PNG/HTML), null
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
cp config/flightwall.example.toml config/flightwall.toml   # then edit your coordinates
```

Raspberry Pi setup: follow [docs/PI_SETUP.md](docs/PI_SETUP.md) (scripts in `tools/pi/`).

## Documents

| Document | Purpose |
|---|---|
| [PROJECT_STATUS](docs/PROJECT_STATUS.md) | Progress, roadmap, next steps |
| [REQUIREMENTS](docs/REQUIREMENTS.md) | Functional and non-functional requirements |
| [HARDWARE](docs/HARDWARE.md) | Inventory, compatibility, purchases |
| [PI_SETUP](docs/PI_SETUP.md) | Step-by-step Raspberry Pi setup (Phase 2) |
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
