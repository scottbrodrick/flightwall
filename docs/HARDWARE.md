# Hardware

Last updated: 2026-12-09. Prices and delivery status are blank until Scott supplies them.

## 1. Inventory — ordered

| # | Component | Manufacturer / model | Qty | Supplier | Price | Purchase | Delivery | Compatibility notes |
|---|---|---|---|---|---|---|---|---|
| H1 | 64×64 RGB LED matrix, P3 (3 mm), HUB75E, board P3-64x64-2012-20B-1.2 QD | WatangTech, Amazon ASIN B0FCYCBN3L (ASSUMPTION: this listing — confirm) | 3 (D-021) | Amazon | — | Ordered | At least 1 received (photo 2026-12-09) | See §2. HUB75E, 1/32 scan, 5 V confirmed; driver chips and power draw unverified. |
| H2 | Raspberry Pi 4 Model B, 2 GB | Raspberry Pi Ltd | 1 | PiShop | — | Ordered | Received | CONFIRMED supported by bonnet (Adafruit guide). Rev 1.5; set up and verified 2026-12-09 (1652 MB free at idle). Memory under full load still to measure in Phase 5. |
| H3 | Triple LED Matrix Bonnet for Raspberry Pi with HUB75 | Adafruit #6358 | 1 | DigiKey | — | Ordered | — | See §3. |
| H4 | HighPi Pro 5V cooling fan | HighPi / PiShop | 1 | PiShop | — | Ordered | — | OPEN: mounts on a HighPi case — confirm it can be used without that case and whether its header connection conflicts with the bonnet occupying the GPIO header. |
| H5 | 5.1 V / 3 A USB-C power supply, UL-listed | (Raspberry Pi official, ASSUMPTION) | 1 | PiShop | — | Ordered | — | Bench/development power for the Pi only (DECISION). |
| H6 | Micro-HDMI to HDMI cable, 3 ft | — | 1 | PiShop | — | Ordered | — | Setup/debug only; not installed in final unit. |

Excluded: the CanaKit Raspberry Pi belongs to another project.

## 2. WatangTech 64×64 panels — verification status

Sources: Amazon listing title ("WatangTech 64x64 RGB LED Matrix Panel P3.0 3mm Pitch HUB75"; the rest
of the page blocks automated reads) and Scott's photo of the back of one panel (2026-12-09).

From the photo: board silkscreen **P3-64x64-2012-20B-1.2 QD**, batch label **P3-HS260710-500**, a
"QC PASS" sticker, input connector marked **HUB75E** (left), a second 2×8 connector marked **OUT**
(right, so panels can be chained), a **4-pin power header marked +5V / GND**, two data halves (upper and
lower) each with 12 column-driver chips (CR/CG/CB groups), 8 row-driver chips (UT1–UT8) down the middle,
four 220 µF / 10 V capacitors, and many brass threaded inserts in the plastic frame. Chip part numbers
are not legible at this resolution.

| Spec | Value | Status | How to verify |
|---|---|---|---|
| Resolution | 64×64 | CONFIRMED (listing + board name) | — |
| Pixel pitch | 3.0 mm | CONFIRMED (listing + "P3" board name) | — |
| Panel size | 192 × 192 mm (64 × 3 mm) | ASSUMPTION (derived from pitch; frame looks flush) | Measure |
| Assembled display | 576 × 192 mm (22.7 × 7.6 in), 192×64 px | ASSUMPTION | Measure after assembly |
| Interface | HUB75E (2×8 IDC with E address line), IN + OUT | CONFIRMED (silkscreen) | — |
| E-line pin | Pin 8 (where plain HUB75 has GND) | CONFIRMED from OUT-connector labels (G1 GND G2 **LE** LB LD LAT GND / R1 B1 R2 B2 LA LC CLK OE) | Set the bonnet's E switch to the pin-8 position; if rows overlap, try the other |
| Scan | 1/32 | CONFIRMED by inference: 5 address lines (A–E) on a 64-row panel with two data halves = 32 multiplexed rows | Phase 3 test |
| Column driver chip | **FM6124EJ** (FuMan), 24-pin SSOP, 24 per panel (UR/UG/UB) | CONFIRMED (close-up photo 2026-12-09) | FM6124 behaves as a standard shift-register driver (listed as known-working by SmartMatrix); the special init (`--led-panel-type=FM6126A`) is for FM6126A/B, so we start with default panel type |
| Input buffer (U2) | 74HC245 | CONFIRMED (close-up photo 2026-12-09) | — |
| Row driver (UT1–UT8) | HX6016SPG, 16-pin SOP, 8 per panel | Marking CONFIRMED; function ASSUMPTION (row driver, from position/count). No public datasheet found | Phase 3: start with `--led-row-addr-type=0`; if rows are wrong, step through the other row-address types |
| Supply voltage | 5 V DC | CONFIRMED (header silkscreen +5V/GND) | — |
| Power connector | 4-pin header (2 × +5V, 2 × GND, ASSUMPTION on pin split) | Header CONFIRMED | Check included power pigtail |
| Max power | ~20 W / 4 A per panel (full white, max brightness) | ASSUMPTION (Waveshare P3 64×64 spec as proxy) | Measure in Phase 3 |
| Mounting | Brass threaded inserts in frame (size likely M3) + 4 large round posts (likely magnet screw sockets) | Inserts CONFIRMED; thread size ASSUMPTION | Test-fit an M3 screw |
| Orientation | Arrows on PCB show data flow left→right and display "up" | CONFIRMED (silkscreen) | Mount all panels with arrows matching |
| Included cables | HUB75 ribbon + power pigtail | ASSUMPTION | Unbox |
| Quantity | 3 | CONFIRMED (Scott, 2026-12-10: "I ordered 3 panels") | Design is 3 panels (D-021) |

**Why the chips matter:** rpi-rgb-led-matrix runs most panels with default settings, but some
driver chips (FM6126A, FM6127) need `--led-panel-type=FM6126A`, and some row drivers need a different
`--led-row-addr-type` (e.g. shift-register types such as DP32020 / SM5368 / ICN2013 instead of a
74HC138-style decoder). Wrong settings show a blank, garbled or half-lit panel, not damage, so this
can also be settled by trial in Phase 3. A sharp close-up of one large chip and one UT chip would let
us set it correctly first time.

## 3. Adafruit Triple LED Matrix Bonnet #6358 — verified from Adafruit's guide

Source: learn.adafruit.com/adafruit-triple-led-matrix-bonnet-for-raspberry-pi-with-hub75

| Item | Finding | Status |
|---|---|---|
| Pi compatibility | Any 40-pin Pi including Pi 4 and Pi 5; Pi 4/5 recommended | CONFIRMED |
| Outputs | 3 parallel HUB75 ports ("active3" pinout); guide says connect Port 2 to the center panel | CONFIRMED |
| Panel sizes | 16×32, 32×32, 32×64, 64×64 | CONFIRMED |
| Pi 4 software | rpi-rgb-led-matrix with `--led-gpio-mapping=regular --led-parallel=3` (what we use, D-021) | CONFIRMED |
| 64×64 address E | On-board slide switch selects E on IDC pin 4 or pin 8; try the other position if rows overlap | CONFIRMED |
| Level shifting | 74AHCT245 3.3 V → 5 V | CONFIRMED |
| Hardware PWM | "Quality" mode works without soldering; requires disabling Pi audio (`snd_bcm2835`) | CONFIRMED |
| Power | No on-board power input or regulation for panels; panels need their own 5 V supply (≥10 A recommended for multiple panels) | CONFIRMED |
| Powers the Pi? | Not stated in the guide | OPEN — assume NO; the Pi needs its own 5 V feed |
| STEMMA QT | Shares SDA/SCL with Port 3; don't use both | CONFIRMED |

## 4. Compatibility summary

- Pi 4 + bonnet #6358: CONFIRMED compatible.
- Bonnet + these 64×64 HUB75E panels: CONFIRMED in principle (E line on pin 8, 1/32 scan); driver chipset OPEN.
- Topology: one panel per port, ports 1, 2 and 3 in parallel (PROPOSED, see D-004). This gives the best
  refresh rate the bonnet offers because each port only drives 64×64.
- HighPi Pro fan + bonnet on the same header: OPEN.
- Raspberry Pi OS Lite 64-bit (Debian 13 trixie) + rpi-rgb-led-matrix on Pi 4: TESTED 2026-12-09 (builds and imports; panels untested until Phase 3).

## 5. Power budget (preliminary — to be replaced by measurements)

| Load | Worst case | Expected typical (black background, ~60 % brightness) |
|---|---|---|
| 3 × panels | 3 × 4 A = 12 A | 1.5–3 A total (ASSUMPTION; mostly black pixels) |
| Raspberry Pi 4 + fan | 3 A (PSU rating) | 0.7–1.2 A |
| **Total at 5 V** | **15 A (75 W)** | **~2.5–4 A** |

**Three-panel note (2026-12-10, OPEN):** the Mean Well LRS-75-5 is rated 14 A. On the bench the Pi
has its own adapter, so the PSU only carries the panels (12 A worst case): fine. For the final
single-cord build (Pi fed from the same supply) the theoretical worst case, 15 A, exceeds 14 A.
Options: a software brightness/current cap (the display is mostly black, so real draw is far lower),
or the larger LRS-100-5 (5 V, 18 A) if Phase 3 measurements call for it. Decide after measuring.

Software will also cap brightness, which bounds worst-case current. Final sizing waits for Phase 3
measurements (DECISION per requirements §10).

## 6. Remaining hardware

### Needed before bench testing (Phase 3) — buy now

| Item | Recommendation | Why | Status |
|---|---|---|---|
| High-endurance microSD, 32 GB | SanDisk High Endurance or Samsung PRO Endurance, 32 GB | Built for continuous writes | PROPOSED |
| Bench 5 V supply for panels | **Mean Well LRS-75-5** (5 V, 14 A, enclosed, UL-recognized, adjustable output — verify on datasheet before ordering). Becomes the final supply if measurements allow. | Covers the 12 A three-panel worst case on the bench; final build with the Pi on the same supply needs the check in §5 | PROPOSED — see §7 |
| AC cord for the PSU bench setup | 18 AWG 3-conductor grounded cord with ring/fork terminals, or have it wired by a qualified person | Mains — see WIRING.md safety notes | PROPOSED |
| 5 V distribution | Wago 221 lever-nut junctions (one + and one −, ≥ 4 ports each) with an inline blade-fuse holder per panel branch; 14 AWG feed, 18 AWG branches | One fused branch per panel (three), plus a fourth (5 A) if the Pi is fed from it later | **IN USE** on the bench (Scott, 2026-12-11) — replaces the earlier fuse-block suggestion |
| Blade fuses | 7.5 A per panel branch, 5 A for the Pi branch | Wire protection | PROPOSED |
| Inexpensive DC clamp meter or inline USB-C / DC watt meter | e.g. a 5 V-capable DC clamp meter | Phase 3 power measurements | PROPOSED |
| GPIO stacking header or short standoffs (M2.5) | To support bonnet over the Pi | Mechanical support while plugging cables | PROPOSED |

The Pi stays on its own USB-C adapter during bench testing (DECISION).

### Needed later (Phase 7) — do not buy yet

- Enclosure (ready-made, matte black, ≥ 590 × 210 mm opening (three panels, 576 × 192 mm), ≥ 50 mm depth behind panels).
  Candidates: deep shadow-box frame (about 8 × 16 in) or an aluminum display/sign cabinet.
- Smoked/LED-black transparent acrylic front cut to size (e.g. LED-specific black acrylic such as
  "Black LED" grades — PROPOSED, verify transmission ~ 30–50 %).
- Single-cord power inlet (IEC C14 with fuse + switch) or an external listed adapter, per D-007.
- Internal Pi power: USB-C pigtail fed from the 5 V bus (keeps the Pi's input protection).
- Metal mounting rails/brackets (e.g. aluminum flat bar or 2020 extrusion, M3 screws, magnets,
  standoffs), strain-relief cable glands, insulated ferrules and terminal covers.

## 7. Open hardware questions

1. ~~Panel quantity~~ — resolved: 3 panels, 192×64 (D-021, 2026-12-10; replaces D-019).
2. ~~Driver chips~~ — resolved: FM6124EJ column drivers, HX6016SPG row drivers, 74HC245 buffer. Row-address type for HX6016SPG to confirm in Phase 3.
3. Panel power connector type and included cable gauge.
4. Whether the HighPi Pro fan physically fits with the bonnet installed.
5. Measured current at realistic content and at full white.
6. Single-cord architecture: internal mains PSU vs. external listed adapter (D-007).
7. Enclosure choice and front-acrylic tint (affects brightness setting and appearance).
