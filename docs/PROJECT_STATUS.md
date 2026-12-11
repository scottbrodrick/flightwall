# Project status

Last updated: 2026-12-11 · Current phase: **5 — live tracking** (Phase 3 display bring-up passed 2026-12-11; Phase 3 power/thermal measurements still open)

## Summary
Foundation established: requirements captured, repository layout and architecture proposed, bonnet
specs verified from Adafruit's guide, data providers evaluated. Pi set up (Phase 2). Simulator,
Layout A and airline logos done (Phase 4). All three panels show Layout A correctly on the bench
(2026-12-11). Live data code (providers, selection, service) written and unit-tested; next is the
first live run on the Pi.

## Completed
- [x] Requirements reviewed and recorded (REQUIREMENTS.md)
- [x] Adafruit Triple Bonnet #6358 verified against manufacturer guide (HARDWARE.md §3)
- [x] WatangTech panel: pitch, HUB75E (E on pin 8), 1/32 scan, 5 V confirmed from listing + photo; driver chips still OPEN
- [x] Data provider evaluation and recommendation (ARCHITECTURE.md §4)
- [x] Proposed architecture, repo layout, decisions log
- [x] **Phase 2: Raspberry Pi set up** — check-pi.sh 16/16 PASS (2026-12-09, Scott; TESTING.md)
- [x] `flightwall.geo` + tests — TESTED (23/23 pass, 2026-12-09, cloud dev environment)
- [x] Phase 4: display simulator, shared renderer, Layout A with divider (D-022), ~200 airline logos (D-023)
- [x] **Phase 3 display bring-up:** all 3 panels light, port mapping (D-024), Layout A correct across both seams — PASSED 2026-12-11 (Scott, photo). Current/voltage/thermal measurements still open (TESTING.md)
- [x] Phase 5 code: adsb.fi + adsb.lol fallback (D-027), ADSBDB metadata, commercial-only filter (D-025), closest-aircraft selection with dwell/hysteresis, route sanity check, `python -m flightwall list|run|set-home`, systemd service — TESTED in the cloud with synthetic data (2026-12-11); live run on the Pi pending

## Waiting on Scott
- Live data steps in LIVE_DATA.md (enter home location, first live run, install service).
- Phase 3 measurements: current at 5 V (idle, flight screen, full white), voltage at far panel, temperatures.
- When the High Endurance card arrives: repeat PI_SETUP.md on it (about an hour).
- Purchase prices / delivery dates for the inventory.
- Approve the remaining Phase 3 purchases (HARDWARE.md §6).

## Roadmap with completion criteria

| Phase | Goal | Done when (measurable) | Needs hardware? |
|---|---|---|---|
| 1 Planning | Verify parts, finalize preliminary architecture | All OPEN items in HARDWARE.md §7 #1–#4 answered; Phase 3 purchases approved; repo created | No |
| 2 Pi setup | OS, Wi-Fi, SSH, dev access, libraries, git | Pi boots Pi OS Lite 64-bit; SSH by key from dev computer; `flightwall.local` resolves; rpi-rgb-led-matrix built; repo cloned and `pytest` passes on the Pi | Pi + SD card |
| 3 LED testing | Prove panels + bonnet + power | Every item in TESTING.md Phase 3 checklist recorded with measurements; working matrix flags saved to config | Panels, PSU, distribution |
| 4 Graphics + simulator | Native 192×64 layouts | Simulator renders all layouts from fixtures; golden-image tests pass; ≥ 25 common airline logos; Scott approves look on simulator, then on panels | No (panels for final check) |
| 5 Live tracking | Real data → correct aircraft | Provider + metadata + selection + cache implemented with tests; 24 h live run logs show ≤ 1 unwanted switch per hour and zero crashes; API usage within limits | No (Pi for soak) |
| 6 Web panel | Control & diagnostics | All F-15 settings change behavior live and persist across restart; works on iPhone Safari + desktop; diagnostics page shows temp/uptime/API stats | Pi |
| 7 Electrical + enclosure | Single cord, mounted in enclosure | D-007 decided; TESTING.md Phase 7 checklist passed; enclosure closed 4 h within thermal limits | Enclosure, power parts |
| 8 Deployment | Appliance behavior | TESTING.md Phase 8 checklist passed incl. 7-day soak; operating + maintenance guide written; wall mounted | Everything |

Phases 4–6 software work can run in parallel with hardware phases 2–3.

## Can be built and tested now, before hardware arrives
1. Display simulator (PNG + browser view with LED dots, seams, 576×192 mm scale).
2. Data models, config loading/validation.
3. Position providers and parsers, using recorded fixtures (and live calls from the dev computer).
4. Selection algorithm, hysteresis, status classification.
5. Metadata service + SQLite cache.
6. Renderer, fonts, layouts, airline logo library.
7. Web control panel against the simulator.
8. systemd units and install script (validated on the Pi later).

Only matrix-driver tuning, power, thermal and enclosure work truly needs the hardware.

## Recommended development environment
- **Dev computer: Scott's Mac** (DECISION 2026-12-09; the PC works too if ever needed — nothing here is Mac-only).
  Python 3.11+ (Homebrew or python.org), VS Code with the Python and Remote-SSH extensions, git,
  Raspberry Pi Imager. Develop and run the simulator locally — no Pi needed. macOS's built-in
  Bonjour resolves `flightwall.local` with no extra setup.
- **Raspberry Pi:** Raspberry Pi OS Lite 64-bit flashed with Raspberry Pi Imager (pre-set hostname
  `flightwall`, Wi-Fi, SSH key, user). Edit/run on the Pi via VS Code Remote-SSH for hardware work.
- **Source control:** private GitHub repo; the Pi pulls from it (deploy key, read-only).
- **Never** store API keys in the repo; `/etc/flightwall/secrets.env` on the Pi.

## Next step
First live run on the Pi (LIVE_DATA.md), then a 24 h run. In parallel: Phase 3 power and thermal
measurements, then the web control panel (Phase 6).

## Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Panel chipset needs special init | Blank/garbled panel | Library supports common chips; identify from photo on arrival |
| Free API terms change (feeder/key requirement) | Loss of data | Two providers behind one interface; local receiver as fallback option |
| Callsign route DB wrong | Wrong route shown | Sanity check vs. track; hide if inconsistent (D-010) |
| Heat in closed enclosure 24/7 | Throttling, LED aging | Measure in Phase 3/7; vents + fan; brightness cap |
| Mains wiring inside enclosure | Safety | Qualified person or DC-only option (D-007) |
| Pi 4 2 GB memory | Unlikely constraint | Measure in Phase 5 soak |
| Panel seam gaps visible through acrylic | Appearance | Tight mounting on rail; layout avoids text on seams |
