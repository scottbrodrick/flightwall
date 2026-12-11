# Wiring and electrical design

Status: **preliminary**. Nothing here has been built or measured. Values are PROPOSED and will be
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

## Phase 3 bench wiring (Pi on its own adapter)

```
 120 V AC outlet
      │  (grounded 3-wire cord, wired by qualified person if needed)
      ▼
┌─────────────────────┐
│ Mean Well LRS-75-5  │  L  N  ⏚  │  -V  -V  +V  +V
└─────────────────────┘            │
                                   │ 14 AWG red (+5V) / black (GND), ≤ 0.5 m
                                   ▼
                      ┌──────────────────────────┐
                      │ Fused DC distribution     │
                      │  F1 7.5A ─► Panel L power │  18 AWG pigtail (supplied cable)
                      │  F2 7.5A ─► Panel C power │
                      │  F3 7.5A ─► Panel R power │
                      │  GND bus ─► all panels    │
                      └──────────────────────────┘

 Raspberry Pi 4 ◄── USB-C 5.1 V/3 A adapter (separate wall outlet)
      │ 40-pin header
      ▼
 Adafruit Triple Bonnet #6358
   Port 1 ── HUB75 ribbon ──► Panel L (IN)
   Port 2 ── HUB75 ribbon ──► Panel C (IN)   (Adafruit: port 2 to the center panel)
   Port 3 ── HUB75 ribbon ──► Panel R (IN)
```

**Common ground:** the Pi and panels share ground through the HUB75 ribbon GND pins. That is the
normal configuration for these panels; no extra ground wire between Pi and PSU is needed on the bench
(ASSUMPTION — confirm no ground-loop artifacts in Phase 3).

Port-to-panel assignment for left/right will be confirmed in Phase 3 and fixed in software if swapped.

## Wire gauge and fuses (PROPOSED)

| Run | Max current | Wire | Fuse | Notes |
|---|---|---|---|---|
| PSU → distribution | 12 A bench / 15 A final | 14 AWG copper, ≤ 0.5 m | (PSU has internal protection) | Drop ≈ 0.1 V at 12 A over 1 m loop |
| Distribution → each panel | 4 A | 18 AWG (or supplied pigtail if ≥ 20 AWG and ≤ 30 cm) | 7.5 A blade | Fuse protects the wire, not the panel |
| Distribution → Pi (final build) | 3 A | 18–20 AWG to USB-C pigtail | 5 A blade | Keeps the Pi's own input protection in circuit |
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
