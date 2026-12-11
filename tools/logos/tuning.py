"""Per-airline settings for build_logos.py. Keys are ICAO airline designators.

variants  : SVG files to try, in order. Default: full-color icon; if its lit pixels come out too
            dark to read on black LEDs, build_logos falls back to the white "icon-dark" variant.
threshold : 0-1 coverage needed to light a pixel (lower keeps thin strokes)
pad       : black border in pixels around the art (32×32 total)
palette   : explicit LED colors to snap to (default: colors found in the SVG)
tile      : draw the art on a rounded tile of this color (for marks that need a background)
round     : clip the finished art to a rounded square with this corner radius
"""
DEFAULT = {"variants": ["icon", "icon-dark"], "threshold": 0.45, "pad": 1, "palette": None, "tile": None}

# Tuned by eye at 32×32 for carriers common over Naperville / ORD / MDW (2026-12-11).
TUNING: dict[str, dict] = {
    "UAL": {"threshold": 0.5, "round": 5},                          # globe on United blue tile, rounded (Scott)
    "AAL": {"threshold": 0.4},                                      # flight symbol, red/white/blue
    "SWA": {"threshold": 0.4},                                      # heart
    "DAL": {"threshold": 0.4},                                      # red widget
    "FFT": {"threshold": 0.4},                                      # green "F"
    "ASA": {"slug": "alaska-airlines"},   # catalog also lists Hawaiian under ASA; hand-made tile used
    "ACA": {"threshold": 0.35},                                     # maple leaf roundel
    "AAY": {"threshold": 0.4},                                      # Allegiant sun
    "MXY": {"threshold": 0.4},                                      # Breeze check
    "DLH": {"variants": ["icon"], "tile": (255, 180, 0), "palette": [(10, 25, 90)], "pad": 3, "threshold": 0.4},
    "BAW": {"threshold": 0.3},                                      # thin speedmarque
    "AMX": {"variants": ["icon-dark"]},
    "LOT": {"variants": ["icon-dark"]},
    "QTR": {"variants": ["icon-dark"]},
    "ICE": {"variants": ["icon-dark"]},
}
