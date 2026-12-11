# Backlog

## Now (Phase 1 → 2)
- [ ] Scott: confirm panel quantity, prices, delivery dates
- [ ] Scott: approve Phase 3 purchases (microSD, Mean Well LRS-75-5, fused distribution, wire, meter)
- [ ] Create private GitHub repo and push foundation (pending approval)
- [ ] Phase 2 setup guide: Imager settings, first boot, SSH key, matrix library build

## Next (software, no hardware needed)
- [x] `models.py` (2026-12-09); `config.py` + tests still to do
- [x] Simulator display (PNG/HTML, LED dot rendering, panel seams, physical scale) (2026-12-09)
- [x] Bitmap font selection (public-domain X11 fonts + MIT tom-thumb) and first standard layout (2026-12-09)
- [ ] Scott reviews the first layout in the simulator; iterate on spacing, colors, what goes where
- [ ] Rotating detail line (city names that don't fit, heading, owner) and private/GA layout variant
- [x] Airline logos (D-023, 2026-12-11): ~200 converted from Soaring Symbols + 17 hand-made; tuned set for ORD/MDW carriers. Scott to review the sheet; check each on the real panels in Phase 3
- [ ] Record provider fixtures (airplanes.live, adsb.lol, ADSBDB) near Naperville
- [ ] Position providers + parsers + resilience
- [ ] Selection algorithm + hysteresis + status classification
- [ ] Metadata cache (SQLite)
- [ ] Airline logo pipeline (source images → 48×48 pixel art, hand-touched); start with carriers common at ORD/MDW

## Later
- [ ] Web control panel (Phase 6)
- [ ] Night dimming, weather idle mode (weather provider TBD; NWS API is free)
- [ ] Enclosure selection + acrylic (Phase 7)
- [ ] Read-only overlay root FS evaluation
- [ ] Future enhancements: REQUIREMENTS F-18
