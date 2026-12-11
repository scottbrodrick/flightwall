# Wiring and electrical design

Status: **preliminary**. The Phase 3 bench rig is built and lights all three panels (2026-12-11); nothing has been measured yet. Values are PROPOSED and will be
finalized after Phase 3 measurements.

## Safety rules

- **Two separate worlds.** Mains (120 V AC) wiring and low-voltage (5 V DC) wiring are kept physically
  separate, use different wire colors, and never share a terminal block.
- **Mains wiring requires competence.** Connecting an AC cord to an open-frame/enclosed PSU terminal
  strip is mains work. If you are not comfortable with it, have a qualified person do it, or choose the
  external listed-adapter option in D-007, which keeps all mains voltage outside the enclosure.
- The PSU's protective-earth (FG / ⏚) terminal is always connected to the cord's ground conductor. A
  metal enclosure or metal mounting rail is bonded to earth.
- 5 V at up to 15 A is not a shock hazard but is a **fire** hazard: every branch is fused, every conductor is
  sized for its fuse, terminals are insulated (ferrules / covered terminals), and nothing hangs from
  connectors (strain relief).
- Unplug before touching anything. Let the PSU sit 1 minute after unplugging.

## Phase 3 bench wiring (Pi on its own adapter) — 3 panels, inline fuses + Wago junctions

Updated 2026-12-11 for the parts Scott actually used: inline blade-fuse holders and Wago lever-nut
junctions instead of a fuse block. The rig lights all three panels (demo -D4, 2026-12-11).

```
 120 V AC outlet
      │  (grounded 3-wire cord, wired by qualified person if needed)
      ▼
┌─────────────────────┐
│ Mean Well LRS-75-5  │  L  N  ⏚  │  -V  -V  +V  +V
└─────────────────────┘            │         │
              14 AWG black (GND)   │         │  14 AWG red (+5 V), ≤ 0.5 m
                                   ▼         ▼
                   ┌──────────────────┐  ┌──────────────────┐
                   │ Wago "−" junction │  │ Wago "+" junction │   1 feed in, 3 branches out
                   │ (221-414/-415)    │  │ (221-414/-415)    │   per polarity
                   └──┬──────┬──────┬─┘  └──┬──────┬──────┬─┘
                      │      │      │       │      │      │
                      │      │      │     [F1]   [F2]   [F3]   inline blade fuse 7.5 A (ATC/ATO),
                      │      │      │       │      │      │     fuse at the junction end of each branch
                      ▼      ▼      ▼       ▼      ▼      ▼
                   Panel L  Panel C  Panel R power headers (supplied pigtails, 18 AWG or heavier)

 Raspberry Pi 4 ◄── USB-C 5.1 V/3 A adapter (separate wall outlet)
      │ 40-pin header
      ▼
 Adafruit Triple Bonnet #6358
   Port 1 ── HUB75 ribbon ──► Panel C (IN)   center   } Scott's cabling (fits the ribbon
   Port 2 ── HUB75 ribbon ──► Panel L (IN)   left     } lengths). Software maps it:
   Port 3 ── HUB75 ribbon ──► Panel R (IN)   right    } [matrix] port_panels = [2, 1, 3]
```

Rules for this layout:
- **One fuse per panel branch, on the + side, as close to the + junction as practical.** The fuse
  protects that branch's wire; the PSU's own current limit protects the 14 AWG feed.
- **Wago 221 lever nuts:** rated 12–24 AWG, 20 A (UL); the 14 AWG feed and 18 AWG branches fit.
  Each junction needs 4 ports (feed + 3 branches): use a 221-414 (4-port) or 221-415 (5-port), or
  link two smaller ones with a short 14 AWG jumper. Strip 11 mm, push fully home, tug-test each wire.
- Keep the − side unfused (common ground). Label the + and − junctions.
- Mount the Wagos and fuse holders to the back panel/rail (no free-hanging junctions) once the
  enclosure is chosen; on the bench, keep them on a non-conductive surface.
- Later, the Pi can be fed from the same 5 V bus with a fourth branch on a **5 A** fuse to a USB-C
  pigtail (final single-cord build, D-007; see the power check in HARDWARE.md §5).

**Common ground:** the Pi and panels share ground through the HUB75 ribbon GND pins. That is the
normal configuration for these panels; no extra ground wire between Pi and PSU is needed on the bench.

**Port-to-panel mapping:** bonnet port 1 drives the center panel, port 2 the left, port 3 the right.
The library stacks the ports vertically (a 64×192 canvas); `flightwall.display.matrix` moves each
64×64 slice of the 192×64 frame to the right port using `[matrix] port_panels`. Verify with
`sudo .venv/bin/python -m flightwall.display.panel_test ids`: the panels must read L, C, R from
left to right, each showing the port that feeds it.

## Wire gauge and fuses (PROPOSED)

| Run | Max current | Wire | Fuse | Notes |
|---|---|---|---|---|
| PSU → Wago junctions | 12 A bench / 15 A final | 14 AWG copper, ≤ 0.5 m | (PSU has internal protection) | Drop ≈ 0.1 V at 12 A over 1 m loop |
| + Wago junction → each panel (via inline fuse) | 4 A | 18 AWG (or supplied pigtail if ≥ 20 AWG and ≤ 30 cm) | 7.5 A inline blade | Fuse protects the wire, not the panel |
| + Wago junction → Pi (final build) | 3 A | 18–20 AWG to USB-C pigtail | 5 A blade | Keeps the Pi's own input protection in circuit |
| Mains input | ~1.4 A @ 115 V (LRS-75 spec, verify) | 18 AWG 3-conductor cord | 3.15 A slow-blow in IEC inlet | Final build only |

Set the LRS-75-5 output to ~5.15 V with its trim pot (measure at the far panel under load) so the Pi
and panels stay above ~4.9 V. The Pi 4 flags under-voltage below ~4.63 V.

## Final single-cord architecture — options (decision deferred to Phase 7, D-007)

**Option A — internal PSU, one AC cord (recommended if wired by a qualified person).**
IEC C14 inlet with integrated fuse and switch → Mean Well LRS-75-5 inside the enclosure → fused 5 V
distribution → panels + Pi (USB-C pigtail). Clean single cord, no wall brick. Requires mains wiring
inside the enclosure, an earthed chassis and ventilation for the PSU.

**Option B — external listed adapter, DC-only enclosure.**
A UL-listed external 5 V adapter of sufficient current (only viable if measured typical draw is low,
e.g. ≤ 6–8 A with software brightness cap; harder with three panels) → panel-mount DC inlet → fused distribution. No mains inside
the enclosure. Drawbacks: 5 V at high current through a barrel/DC connector, and a brick on the cord.

**Option C — external 12 V or 24 V listed adapter + internal DC-DC converter to 5 V.**
Lower cable current, no mains inside, but one more component.

Decision depends on measured current; Option A is the cleanest appearance, Option B/C the simplest
safety story.
