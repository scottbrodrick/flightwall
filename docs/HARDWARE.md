# Hardware

Last updated: 2026-12-09. Prices and delivery status are blank until Scott supplies them.

## 1. Inventory — ordered

| # | Component | Manufacturer / model | Qty | Supplier | Price | Purchase | Delivery | Compatibility notes |
|---|---|---|---|---|---|---|---|---|
| H1 | 64×64 RGB LED matrix, P3 (3 mm), HUB75 | WatangTech, Amazon ASIN B0FCYCBN3L (ASSUMPTION: this listing — confirm) | 3 (OPEN: confirm qty) | Amazon | — | Ordered | — | See §2. Chipset, scan type, power unverified. |
| H2 | Raspberry Pi 4 Model B, 2 GB | Raspberry Pi Ltd | 1 | PiShop | — | Ordered | — | CONFIRMED supported by bonnet (Adafruit guide). 2 GB is enough for this workload (ASSUMPTION, verify in Phase 2). |
| H3 | Triple LED Matrix Bonnet for Raspberry Pi with HUB75 | Adafruit #6358 | 1 | DigiKey | — | Ordered | — | See §3. |
| H4 | HighPi Pro 5V cooling fan | HighPi / PiShop | 1 | PiShop | — | Ordered | — | OPEN: mounts on a HighPi case — confirm it can be used without that case and whether its header connection conflicts with the bonnet occupying the GPIO header. |
| H5 | 5.1 V / 3 A USB-C power supply, UL-listed | (Raspberry Pi official, ASSUMPTION) | 1 | PiShop | — | Ordered | — | Bench/development power for the Pi only (DECISION). |
| H6 | Micro-HDMI to HDMI cable, 3 ft | — | 1 | PiShop | — | Ordered | — | Setup/debug only; not installed in final unit. |

Excluded: the CanaKit Raspberry Pi belongs to another project.

## 2. WatangTech 64×64 panels — verification status

The Amazon listing title reads "WatangTech 64x64 RGB LED Matrix Panel P3.0 3mm Pitch HUB75".
Amazon blocks automated page reads, so the rest of the listing has not been checked.

| Spec | Value | Status | How to verify |
|---|---|---|---|
| Resolution | 64×64 | CONFIRMED (listing title) | — |
| Pixel pitch | 3.0 mm | CONFIRMED (listing title) | Measure with ruler |
| Panel size | 192 × 192 mm (64 × 3 mm) | ASSUMPTION (derived from pitch) | Measure; check bezel overhang |
| Assembled display | 576 × 192 mm (22.7 × 7.6 in) | ASSUMPTION | Measure after assembly |
| Interface | HUB75 (2×8 IDC), with E address line | Interface CONFIRMED; E line ASSUMPTION | Inspect connector silkscreen for "E" |
| Scan | 1/32 | ASSUMPTION (standard for 64×64 P3; Waveshare equivalent is 1/32) | Silkscreen / listing / test |
| Column driver chip | unknown | OPEN | Read chip markings on the back (e.g. ICN2037, FM6126A, ICN2038S, DP5125, MBI5124) |
| Row decoder | unknown | OPEN | Chip markings (e.g. 74HC138 vs. SM5368/ICN2013 shift-register type) |
| Supply voltage | 5 V DC | ASSUMPTION | Label on power header |
| Max power | ~20 W / 4 A per panel (full white, max brightness) | ASSUMPTION (Waveshare P3 64×64 spec used as proxy) | Measure in Phase 3 |
| Weight, mounting | magnet screws / M3 posts | OPEN | Inspect |
| Included cables | HUB75 ribbon + power pigtail | ASSUMPTION | Unbox |

**Why the chips matter:** rpi-rgb-led-matrix supports most panels with default settings, but some
driver chips (FM6126A, FM6127) need `--led-panel-type=FM6126A`, and some row decoders need a
different `--led-row-addr-type`. Wrong settings show a blank, garbled or half-lit panel, not damage.
When the panels arrive, photograph the back of one panel (all chips readable) and the connector labels.

## 3. Adafruit Triple LED Matrix Bonnet #6358 — verified from Adafruit's guide

Source: learn.adafruit.com/adafruit-triple-led-matrix-bonnet-for-raspberry-pi-with-hub75

| Item | Finding | Status |
|---|---|---|
| Pi compatibility | Any 40-pin Pi including Pi 4 and Pi 5; Pi 4/5 recommended | CONFIRMED |
| Outputs | 3 parallel HUB75 ports ("active3" pinout); guide says connect Port 2 to the center panel | CONFIRMED |
| Panel sizes | 16×32, 32×32, 32×64, 64×64 | CONFIRMED |
| Pi 4 software | rpi-rgb-led-matrix with `--led-gpio-mapping=regular --led-parallel=3` | CONFIRMED |
| 64×64 address E | On-board slide switch selects E on IDC pin 4 or pin 8; try the other position if rows overlap | CONFIRMED |
| Level shifting | 74AHCT245 3.3 V → 5 V | CONFIRMED |
| Hardware PWM | "Quality" mode works without soldering; requires disabling Pi audio (`snd_bcm2835`) | CONFIRMED |
| Power | No on-board power input or regulation for panels; panels need their own 5 V supply (≥10 A recommended for multiple panels) | CONFIRMED |
| Powers the Pi? | Not stated in the guide | OPEN — assume NO; the Pi needs its own 5 V feed |
| STEMMA QT | Shares SDA/SCL with Port 3; don't use both | CONFIRMED |

## 4. Compatibility summary

- Pi 4 + bonnet #6358: CONFIRMED compatible.
- Bonnet + 64×64 HUB75 panels: CONFIRMED in principle; exact panel chipset OPEN.
- Topology: one panel per port, three ports in parallel (DECISION, see D-004). This gives the best
  refresh rate the bonnet offers because each port only drives 64×64.
- HighPi Pro fan + bonnet on the same header: OPEN.
- Raspberry Pi OS Lite 64-bit + rpi-rgb-led-matrix on Pi 4: CONFIRMED widely used; validate in Phase 2.

## 5. Power budget (preliminary — to be replaced by measurements)

| Load | Worst case | Expected typical (black background, ~60 % brightness) |
|---|---|---|
| 3 × panels | 3 × 4 A = 12 A | 1–3 A total (ASSUMPTION; mostly black pixels) |
| Raspberry Pi 4 + fan | 3 A (PSU rating) | 0.7–1.2 A |
| **Total at 5 V** | **15 A (75 W)** | **~2–4 A** |

Software will also cap brightness, which bounds worst-case current. Final sizing waits for Phase 3
measurements (DECISION per requirements §10).

## 6. Remaining hardware

### Needed before bench testing (Phase 3) — buy now

| Item | Recommendation | Why | Status |
|---|---|---|---|
| High-endurance microSD, 32 GB | SanDisk High Endurance or Samsung PRO Endurance, 32 GB | Built for continuous writes | PROPOSED |
| Bench 5 V supply for panels | **Mean Well LRS-100-5** (5 V, 18 A, enclosed, UL-recognized, adjustable output). Becomes the final supply if measurements allow. | Covers 12 A worst case + headroom; adjustable to compensate for drop | PROPOSED — see §7 |
| AC cord for the PSU bench setup | 18 AWG 3-conductor grounded cord with ring/fork terminals, or have it wired by a qualified person | Mains — see WIRING.md safety notes | PROPOSED |
| 5 V distribution | 2 × small bus bars or a fused DC distribution block (blade fuses), 14 AWG feed, 18 AWG branches | Safe one-to-three split | PROPOSED |
| Blade fuses | 7.5 A per panel branch, 5 A for the Pi branch | Wire protection | PROPOSED |
| Inexpensive DC clamp meter or inline USB-C / DC watt meter | e.g. a 5 V-capable DC clamp meter | Phase 3 power measurements | PROPOSED |
| GPIO stacking header or short standoffs (M2.5) | To support bonnet over the Pi | Mechanical support while plugging cables | PROPOSED |

The Pi stays on its own USB-C adapter during bench testing (DECISION).

### Needed later (Phase 7) — do not buy yet

- Enclosure (ready-made, matte black, ≥ 600 × 220 mm opening, ≥ 50 mm depth behind panels).
  Candidates: deep panoramic shadow-box frame (8 × 24 in) or an aluminum display/sign cabinet.
- Smoked/LED-black transparent acrylic front cut to size (e.g. LED-specific black acrylic such as
  "Black LED" grades — PROPOSED, verify transmission ~ 30–50 %).
- Single-cord power inlet (IEC C14 with fuse + switch) or an external listed adapter, per D-007.
- Internal Pi power: USB-C pigtail fed from the 5 V bus (keeps the Pi's input protection).
- Metal mounting rails/brackets (e.g. aluminum flat bar or 2020 extrusion, M3 screws, magnets,
  standoffs), strain-relief cable glands, insulated ferrules and terminal covers.

## 7. Open hardware questions

1. Exact quantity of WatangTech panels ordered (3 likely).
2. Panel driver/row chips and scan type (needs a photo when they arrive).
3. Panel power connector type and included cable gauge.
4. Whether the HighPi Pro fan physically fits with the bonnet installed.
5. Measured current at realistic content and at full white.
6. Single-cord architecture: internal mains PSU vs. external listed adapter (D-007).
7. Enclosure choice and front-acrylic tint (affects brightness setting and appearance).
