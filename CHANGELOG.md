# Changelog

All significant changes. Format loosely follows Keep a Changelog.

## [Unreleased]

### Changed — 2026-12-09
- **Display changed to two panels, 128×64** (D-019, Scott's decision): requirements, layout draft, topology (`--led-parallel=2`, port 3 spare), power budget (11 A worst case), PSU recommendation (Mean Well LRS-75-5), wiring diagram.
- HARDWARE.md: panel quantity (2), column driver FM6124EJ, row driver HX6016SPG, input buffer 74HC245.
- PROJECT_STATUS.md / DECISIONS.md: Mac chosen as primary dev computer (D-018).
- HARDWARE.md: WatangTech panel details from photo (board P3-64x64-2012-20B-1.2 QD, HUB75E with E on pin 8, 1/32 scan, 5 V 4-pin header, OUT connector, mounting inserts).

### Added — 2026-12-09
- Project foundation: repository layout, living documents, example configuration, `.gitignore`.
- `flightwall.geo`: haversine distance, initial bearing, compass labels, unit conversions,
  with 23 passing unit tests.
