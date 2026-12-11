# Testing

Rule: a feature is complete only when it has been verified working, not when code exists.
Physical tests are recorded only after Scott (or Claude via remote access) actually performs them.

## Automated tests (pytest)

Run: `pytest` from the repo root. Live APIs are never called in tests; recorded fixtures live in
`tests/fixtures/`.

| Area | Test file | Status |
|---|---|---|
| Distance, bearing, compass, units | `tests/test_geo.py` | **TESTED** — 23 passing (2026-12-09) |
| Config loading/validation, `set-home` | `tests/test_app.py` | **TESTED** (2026-12-11) |
| Position + ADSBDB response parsing (incl. malformed/missing fields), HTTP errors | `tests/test_providers.py` | **TESTED** with synthetic fixtures (2026-12-11); live responses not yet recorded |
| Aircraft selection: commercial-only, radius, altitude, category, stale, ground, hysteresis, dwell; route sanity check | `tests/test_selection.py` | **TESTED** (2026-12-11) |
| Metadata cache: hit, miss, TTL expiry, negative caching | `tests/test_providers.py` | **TESTED** in-memory cache (2026-12-11); SQLite cache planned |
| Rate limit / timeout / back-off / provider fallback / degraded state / night dimming | `tests/test_app.py` | **TESTED** with fake providers (2026-12-11) |
| Rendering: golden-image comparison per layout; text fits; no fabricated fields | `tests/test_render.py` | **TESTED** — golden images for 8 sample flights + idle clock (2026-12-09) |
| Matrix re-tiling 192×64 → 64×192; simulator geometry, color pipeline | `tests/test_display.py` | **TESTED** (2026-12-09); re-tiling still to be confirmed on real panels |
| Climb/cruise/descent classification | `tests/test_status.py` | **TESTED** (2026-12-09) |
| Web API: settings round-trip, validation errors | `tests/test_web.py` | Planned (Phase 6) |

Golden images (`tests/fixtures/golden/*.png`) are the exact 192×64 frames. After an intended
layout change, regenerate them with `FLIGHTWALL_UPDATE_GOLDEN=1 pytest tests/test_render.py` and
review the changed PNGs in the pull request.

## Manual hardware checklist

Results are recorded with date, who performed it, and measurements.

### Phase 2 — Raspberry Pi setup (procedure: PI_SETUP.md)
- [x] Pi OS Lite 64-bit boots; `ssh flightwall` works by key from the Mac, no password. — **PASSED 2026-12-09 (Scott)**
- [ ] `tools/pi/check-pi.sh` passes with 0 FAIL (64-bit, Wi-Fi, DNS, audio off, isolcpus, `get_throttled=0x0`, LED demo built, `rgbmatrix` imports, pytest passes, git fetch via deploy key). Paste output here with date.
  - [x] **PASSED 2026-12-09 16:37 CST (Scott): 16 passed, 0 warnings, 0 failed.** Pi 4 Model B Rev 1.5, Debian 13 (trixie) Raspberry Pi OS Lite 64-bit, kernel 6.18.65+rpt-rpi-v8, 1844 MB RAM (1652 MB available), 512 GB temporary card (469 GB root), Wi-Fi signal -24 dBm, SoC 49.1 °C idle without fan, `get_throttled=0x0`, rgbmatrix at faa35bb, pytest 23 passed. First install attempt failed on missing Pillow headers; fixed by D-020 (PR #4).

### Phase 3 — display

**Display bring-up PASSED 2026-12-11 (Scott, photo):** `panel_test frame` shows Layout A on all
three panels in the correct left/center/right order, upright, with text continuous across both
seams. Power, current, refresh and thermal measurements below are still open.

**2026-12-11 (reported by Scott):** all three panels light with the library demo
(`demo -D4 --led-rows=64 --led-cols=64 --led-parallel=3 --led-gpio-mapping=regular --led-slowdown-gpio=4`);
no `--led-panel-type` needed. Cabling: port 1 = center, port 2 = left, port 3 = right (D-024).

Panel test command (on the Pi, from `~/flightwall`):

| Command | Expected |
|---|---|
| `sudo .venv/bin/python -m flightwall.display.panel_test ids` | Left to right: red **L** "PORT 2", green **C** "PORT 1", blue **R** "PORT 3"; colored border around each whole panel, letters upright |
| `sudo .venv/bin/python -m flightwall.display.panel_test frame` | Layout A sample (UA1544 ORD → LAX), text continuous across both seams |
| `sudo .venv/bin/python -m flightwall.display.panel_test samples` | Cycles all sample flights and the idle clock every 6 s |

- [ ] Inspect each panel: chips, connector labels, physical damage. Photograph back.
- [ ] Bonnet E-line switch set; bonnet seated on standoffs.
- [ ] Panel 1 alone on Port 1: demo runs, full 64×64, no ghosting or missing rows.
- [ ] Repeat for each panel on each port (catches a bad panel or cable).
- [x] All three panels in parallel (ports 1, 2, 3): correct order left→center→right, orientation upright. — **PASSED 2026-12-11 (Scott, photo of `panel_test frame`)**
- [ ] Color check: pure R, G, B, white, amber, light blue; gray ramp for gamma.
- [ ] Refresh: library-reported refresh ≥ 200 Hz target; no visible flicker by eye and on phone camera.
- [ ] Brightness range: readable at 10 %, comfortable at intended daytime level.
- [ ] Current at 5 V: idle black, typical flight screen, full white at 100 % and at the brightness cap.
- [ ] Voltage at far panel under full-white load ≥ 4.9 V.
- [ ] Temperatures after 1 h full brightness: panels, PSU, Pi SoC (`vcgencmd measure_temp`), no throttling (`vcgencmd get_throttled` = 0x0).

### Phase 5 — live data (procedure: LIVE_DATA.md)
- [x] `python -m flightwall list` on the Pi returns aircraft with the real home location. — **PASSED 2026-12-11 (Scott)**: adsb.fi returned 5 aircraft; only AAL985 (A321) passed the commercial filter (C172 N-number, FSR business jet, no-callsign target excluded); ADSBDB returned American Airlines / Airbus A321 / route ORD→AUS. The aircraft was heading NE toward ORD, so the database route was likely reversed → direction check added to D-010. (First try: airplanes.live HTTP 403, fixed by D-027.)
- [ ] `sudo .venv/bin/python -m flightwall run` shows a real overhead flight; identity checked against a flight-tracking website.
- [ ] Service installed (`tools/pi/install-service.sh`); display comes back by itself after `sudo reboot`.
- [ ] 24 h run: `journalctl -u flightwall` shows ≤ 1 unwanted switch per hour, no crashes, no rate-limit errors.

### Phase 7 — electrical and enclosure
- [ ] Earth continuity cord ground ↔ PSU FG ↔ metal chassis < 0.1 Ω.
- [ ] Every DC branch fused; fuse ratings ≤ wire ampacity.
- [ ] No exposed conductors; mains and DC separated; strain relief on cord.
- [ ] Enclosure closed, 4 h at typical content: internal air temp, Pi SoC < 70 °C, PSU within derating.
- [ ] Acrylic: readability and color at day/night brightness, no glare hot spots.

### Phase 8 — reliability
- [ ] Cold boot to first aircraft displayed: time recorded (target < 90 s).
- [ ] Pull power during operation ×10: boots cleanly every time, SD not corrupted.
- [ ] Wi-Fi router off 10 min → display shows degraded state → recovers automatically.
- [ ] Block API host (firewall) → fallback provider used → recovers.
- [ ] Kill core process → systemd restarts it < 10 s.
- [ ] 7-day continuous run: no crashes, memory stable, SD writes measured.

## Acceptance criteria for v1.0
All M requirements in REQUIREMENTS.md met, all automated tests pass, all manual checklists above
complete, and 7-day soak test passed.
