# Architecture

Status: PROPOSED (Phase 1). Only `geo.py` exists in code today.

## 1. System overview

```
             Internet                                Raspberry Pi 4 (Pi OS Lite 64-bit)
 ┌─────────────────────────┐        ┌──────────────────────────────────────────────────────────┐
 │ adsb.fi / adsb.lol       │◄──────┤ flightwall-core (systemd, Restart=always, WatchdogSec)    │
 │  (positions, every ~8 s) │       │                                                          │
 │ ADSBDB (aircraft, routes)│◄──────┤  PositionProvider ─► Selector ─► MetadataService ─┐      │
 └─────────────────────────┘        │       (+fallback)      (geo.py)   (cache.py/SQLite)│      │
                                    │                                                   ▼      │
                                    │  LogoStore ───────────────────────────────► Renderer     │
                                    │                                        (Pillow 192×64)   │
                                    │                                               │          │
                                    │            ┌────────────────┬─────────────────┤          │
                                    │            ▼                ▼                 ▼          │
                                    │      MatrixDisplay     PreviewSink       HistoryLog      │
                                    │  (rpi-rgb-led-matrix)  (/run/…/frame.png) (SQLite)       │
                                    └────────────┬─────────────────┬──────────────────────────┘
                                                 │ GPIO            │ state.json + frame.png
                                      Triple Bonnet → 3 panels     ▼
                                                    ┌─────────────────────────────────────┐
              Mac / PC / iPhone / iPad (LAN) ─────► │ flightwall-web (FastAPI, unprivileged)│
                                                    │ settings, live preview, diagnostics  │
                                                    └─────────────────────────────────────┘
 Development computer: same core with SimulatorDisplay (PNG / browser) and recorded fixtures.
```

## 2. Modules and responsibilities

| Module | Responsibility | Depends on |
|---|---|---|
| `geo` | Distance, bearing, compass (done) | stdlib |
| `models` | `Aircraft` (position snapshot), `AircraftInfo` (type, reg, operator), `Route`, `DisplayState`; every field Optional with explicit `None` = unknown | stdlib dataclasses |
| `config` | Load TOML, validate (Pydantic), defaults, atomic write-back from web UI | pydantic, tomli-w |
| `providers.positions.*` | `PositionProvider.fetch(lat, lon, radius_nm) -> list[Aircraft]`; one class per source; parse + normalize; raise typed errors (Timeout, RateLimited, BadResponse) | requests |
| `providers.metadata.*` | `lookup_aircraft(hex)`, `lookup_route(callsign)`, `lookup_airline(icao)` | requests, cache |
| `cache` | TTL cache: in-memory LRU in front of SQLite table; negative caching | sqlite3 |
| `selection` | Filter (radius, altitude, category, staleness, ground), rank by distance, hysteresis + minimum dwell to prevent flip-flopping | geo, models |
| `status` (in selection) | Climbing / cruising / descending from `baro_rate` with deadband (±300 fpm), fallback to altitude trend | models |
| `render` | Layouts (standard, private/GA, military, idle clock, message), themes (color palettes), BDF fonts, icons; pure function `DisplayState -> PIL.Image(192×64)` | Pillow |
| `logos` | Map airline ICAO → 64×64 / 32×32 pixel-art PNG; fallback text badge when no logo | Pillow |
| `display` | `Display.show(image)`: `MatrixDisplay` (re-tiles 192×64 → 64×192 for parallel ports, brightness), `SimulatorDisplay` (PNG/HTML with LED dot rendering, panel seams, physical scale), `NullDisplay` (tests) | rgbmatrix (Pi only) |
| `storage` | Flight history (one row per aircraft shown), API usage counters; WAL, batched commits | sqlite3 |
| `system` | Health (last successful fetch, frame age, CPU temp, throttling flags via `vcgencmd`), systemd watchdog pings, uptime | stdlib |
| `web` | FastAPI app: settings forms, live preview (polls frame.png), history, diagnostics, restart (via polkit-limited `systemctl restart`) | fastapi, uvicorn |
| `app` / `__main__` | Main loop: poll scheduler, state machine (TRACKING / IDLE / DEGRADED), frame loop at ~10 fps for animations | all of the above |

Interfaces between modules are plain Python ABCs and dataclasses so a provider, display or layout can
be swapped without touching the rest.

## 3. Runtime behavior

- **Two loops:** data loop (every `poll_interval_seconds`, default 8 s) and render loop (~10 fps, only
  redraws when state or clock changes). Matrix library refresh runs in its own C++ thread.
- **States:** `TRACKING` (eligible aircraft), `IDLE` (none; configured idle mode), `DEGRADED`
  (data stale > 60 s: show last aircraft greyed out with a small "no data" indicator, then idle clock).
- **Fault handling:** per-request timeout 5 s; on error, exponential back-off 8 → 16 → 32 → 60 s
  and switch to fallback provider after 3 consecutive failures; HTTP 429 honours `Retry-After`.
  Malformed records are dropped individually, never crash the loop.
- **Supervision:** systemd `Restart=always`, `WatchdogSec=60` (core pings only when the data and
  render loops are healthy), `After=network-online.target` but **no hard dependency** on the network:
  the display starts immediately and shows a "connecting" screen.
- **SD-card care:** see D-016.

## 4. Aircraft data providers — evaluation (2026-12-09)

Sources: provider docs pages and FlyItalyADSB's comparison (updated 11 Nov 2026). Items marked
ASSUMPTION come from memory/community knowledge and must be re-checked before implementation.

| Provider | Positions | Cost | Key | Rate limit | Route data | Reg/type | Terms | Fit for 24/7 home use |
|---|---|---|---|---|---|---|---|---|
| **airplanes.live** | REST `/v2/point/{lat}/{lon}/{nm}`, ≤ 250 nm | Free | None (today) | 1 req/s | No | Yes (`r`, `t`, `desc`, `ownOp` fields — ASSUMPTION) | Non-commercial; no SLA. **Feeder-only since Aug 2026 (HTTP 403)** | Not usable (D-027) |
| **adsb.lol** | REST, readsb-compatible point query (ASSUMPTION: same `/v2/point` shape) | Free | None (today); future key via feeding | Dynamic | Yes: `routeset` endpoint (ASSUMPTION) | Yes | ODbL data, BSD code | **Good — fallback + route cross-check** |
| ADS-B Exchange | REST via RapidAPI | ~$10 / 10k req/month | Yes | 10k/month | No | Yes | Non-commercial community tier | Poor: 10k req/month ≈ one request every 4.5 min |
| OpenSky Network | REST bounding box | Free | OAuth2 account for more credits | 4,000 credits/day with account (~1 req per 22 s for small box) | Limited | Limited | Non-commercial without license | Fallback only |
| adsb.fi | REST, ≤ 250 nm | Free | None | 1 req/s | No | Yes | Personal, non-commercial | Good alternative |
| FlyItalyADSB | REST | Free tier (30 req/min, 300k/month) | Free key by email | 30/min | History | Yes | Commercial OK, CC BY-SA | Workable alternative (300k/month ≈ 1 req / 8.6 s — just enough) |
| **ADSBDB** | — (metadata only) | Free | None | Not published (ASSUMPTION: modest) | Callsign → route | Hex → type, reg, operator, photo | Free public API | **Good — metadata** |
| FlightAware AeroAPI | Flight status | Personal tier: no minimum, first $5/month of queries free; 10 result sets/min | Yes | 10/min | Authoritative routes | Yes | Personal/academic only | Optional later upgrade for route accuracy (D-011) |

**Recommendation (D-027 replaces D-008; D-009):** adsb.fi (`/api/v3/lat/{lat}/lon/{lon}/dist/{nm}`, 1 req/s, personal non-commercial) → fallback adsb.lol (500/day without key, so every 3 min) for positions at 8 s
(≈ 10,800 requests/day, well within a 1 req/s limit); ADSBDB for aircraft and routes, cached.
Total cost: $0. Keep an eye on the "may require feeding in the future" notes; a cheap local ADS-B
receiver is the hedge (already in the enhancement list).

**Data honesty rules (D-010):** display only fields the provider returned; unknown → omitted or
shown as "—"; database routes sanity-checked against position/track; blocked/anonymous callsigns
show "PRIVATE" only when the data says so, otherwise "—".

## 5. Display layout (first draft, refined in Phase 4)

**Superseded:** the display is 192×64 again (D-021), with panel seams at x = 64 and x = 128. Layout
options A–D for 192×64 are rendered by `tools/mockups/make_mockups.py` and are under review with
Scott. **Chosen 2026-12-11 (D-022): Option A with a divider line between the flight block and the
route row** (`render_standard` in `flightwall/render/layouts.py`). The 128×64 draft below is kept
for history.

```
x: 0                   31|32                                   63|64                               127
  ┌──────────────────────┬───────────────────────────────────────────────────────────────────────┐
  │   LOGO 32×32         │ UA1234                     (white, 7–8 px bold)          ▲ CLIMB (green)│ y 0-9
  │                      │ United Airlines            (white dim, 5 px)                            │ y 11-17
  │                      │ Boeing 737-800             (white, 5 px)                                │ y 20-26
  ├──────────────────────┴───────────────────────────────────────────────────────────────────────┤
  │ ORD ──✈── LAX                                       (amber codes, 8–9 px)                       │ y 34-43
  │ Chicago → Los Angeles   ⟳ rotates with: 12,350 ft · 285 kt · NE 045° · 2.3 mi (light blue)      │ y 46-52
  │ 12,350ft  285kt  2.3mi                              (light blue, always visible)               │ y 56-62
  └────────────────────────────────────────────────────────────────────────────────────────────────┘
```

At a 4-px-wide font, one 128-px line holds about 30 characters; a 5×7 font about 21. Long city
names rotate every few seconds rather than shrinking. Private/GA variant: registration (e.g. N123AB)
replaces the flight number, operator/type replace airline, no route line if none is known. Colors:
amber/gold airport codes, light blue statistics, white primary info, green tracking status (spec §4).
Palette is tuned on the real panels behind the acrylic.

## 6. Technology evaluation

| Item | Spec preference | Assessment |
|---|---|---|
| Raspberry Pi OS Lite 64-bit | Yes | Keep. Disable onboard audio, add `isolcpus=3` to dedicate a core to matrix refresh (validate). |
| Python | Yes | Keep. Matrix refresh is C++ inside the library, so Python only renders frames — ample on a Pi 4. |
| rpi-rgb-led-matrix | Yes | Keep (required for bonnet on Pi 4). Build from source; Python bindings. |
| Pillow | Yes | Keep. Load BDF fonts converted to PIL format; no anti-aliasing. |
| Flask vs FastAPI | Either | FastAPI (D-012). |
| SQLite | Yes | Keep (stdlib, WAL). |
| systemd | Yes | Keep; use watchdog + `Restart=always`. |
| Git | Yes | GitHub private repo (pending Scott's OK). |

## 7. Matrix configuration starting point (to validate in Phase 3)

`--led-rows=64 --led-cols=64 --led-chain=1 --led-parallel=3 --led-gpio-mapping=regular
--led-slowdown-gpio=4 --led-pwm-bits=11` plus `--led-panel-type` / `--led-row-addr-type` only if the
panel chips require them. Bonnet's E-line switch per Adafruit guide.
