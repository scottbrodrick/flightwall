# Airline logos (32×32, LED-ready)

`<ICAO>.png` files, 32×32 RGB on black, are pasted 1:1 into the display (no runtime scaling).
`airlines.json` maps each ICAO code to its name, IATA code and source. The display finds a logo by
the airline's ICAO code from metadata, or by the callsign prefix (`SWA2817` -> `SWA`).

## Sources

| Source | Logos | License / status |
|---|---|---|
| [Soaring Symbols](https://github.com/soaring-symbols/soaring-symbols) v0.6.5 (npm `soaring-symbols`) | ~185 airlines, converted from the `icon` / `icon-dark` SVGs | Catalog data (names, codes) MIT. **The marks themselves are not licensed by the project**: they are trademarks of each airline, included for identification only (see its DISCLAIMER.md). |
| Hand-made (`tools/logos/handmade.py`) | Alaska, Spirit, JetBlue, SkyWest, Envoy, Republic, PSA, Endeavor, GoJet, Sun Country, FedEx, UPS, Atlas, Kalitta, ABX, ATI, ANA | Simple wordmark tiles drawn with the project's bitmap fonts in brand colors; the names and colors are still the airlines' trademarks. |

Use: identifying the airline of a flight on a personal, non-commercial display in Scott's home
(nominative use). This repository is private; don't publish the logos or use them commercially.
If the repo is ever made public, remove this folder's PNGs and rebuild them locally instead.

## Rebuilding

```bash
pip install cairosvg            # build-time only
npm pack soaring-symbols@0.6.5 && tar xzf soaring-symbols-0.6.5.tgz
python tools/logos/build_logos.py package/
```

Per-airline tweaks live in `tools/logos/tuning.py`; hand-made tiles in `tools/logos/handmade.py`.
Logos are never downloaded at runtime.
