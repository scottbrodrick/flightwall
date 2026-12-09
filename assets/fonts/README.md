# Bitmap fonts

BDF bitmap fonts, rendered pixel-for-pixel (no anti-aliasing, D-014). Copied from
[hzeller/rpi-rgb-led-matrix/fonts](https://github.com/hzeller/rpi-rgb-led-matrix/tree/master/fonts)
and trimmed to code points 32–255 (ASCII + Latin-1, which includes `°`) to keep the repo small.

| File | Cell | Used for | License |
|---|---|---|---|
| `4x6.bdf` | 4×6 | Cities, statistics, small labels | Public domain (X11 misc-fixed) |
| `5x7.bdf` | 5×7 | Airline name, aircraft type | Public domain |
| `5x8.bdf`, `6x9.bdf` | | Spares for layout experiments | Public domain |
| `6x10.bdf` | 6×10 | Flight number fallback | Public domain |
| `6x13B.bdf`, `7x13B.bdf` | bold | Flight number, airport codes | Public domain |
| `tom-thumb.bdf` | 3×5 (4 px advance) | Tiny labels | MIT, © Brian J. Swetland / robey — see https://robey.lag.net/2010/01/23/tiny-monospace-font.html |

To add a font: drop a `.bdf` here (trim large Unicode fonts with `tools/trim_bdf.py`) and refer to it
by file stem in `flightwall.render.fonts`.
