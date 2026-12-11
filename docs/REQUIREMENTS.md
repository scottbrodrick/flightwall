# Requirements

Source: Scott's FlightWall specification (2026-12-09). IDs are stable; changes require a DECISIONS entry.
Priority: M = must for v1.0, S = should for v1.0, L = later (architecture must allow it).

## Functional

| ID | Requirement | Pri |
|---|---|---|
| F-01 | Show the closest eligible aircraft to a configurable home lat/lon (default Naperville, IL) | M |
| F-02 | Configurable tracking radius, default 15 miles (was 5; changed by Scott 2026-12-11, D-029) | M |
| F-03 | Configurable altitude limits and aircraft category filters (commercial, private/GA, military, helicopter…) | M |
| F-04 | Ignore stale positions (configurable, default 30 s) | M |
| F-05 | Hysteresis/dwell so similarly distant aircraft don't flip-flop | M |
| F-06 | Display, where available: airline logo, airline name, flight number, manufacturer + model, origin/destination IATA + city, airplane icon, altitude (ft), ground speed (kt), heading + compass, distance (mi), climb/cruise/descent status | M |
| F-07 | Colors: amber/gold airport codes, light blue stats, white primary info, green tracking status, black background | M |
| F-08 | Graphics designed natively for 192×64 (three panels, D-021); panel count stays configurable | M |
| F-09 | Never fabricate data; unavailable fields are visibly or silently absent, never guessed | M |
| F-10 | Handle missing flight number, route, logo, type gracefully (alternate layouts) | M |
| F-11 | Position refresh every 5–10 s within provider limits | M |
| F-12 | Cache static metadata (aircraft, routes, airlines) separately from positions | M |
| F-13 | Idle modes: clock, clock + weather, last aircraft, expanded radius, blank, custom message; auto-return to tracking | M (clock, blank, message, last) / S (weather, expand) |
| F-14 | Desktop simulator showing LED pixels, panel seams, physical size, available colors | M |
| F-15 | LAN web control panel (Mac, PC, iPhone, iPad): live preview, location, radius, altitude, categories, brightness, night dimming, layout, theme, switching behavior, refresh interval, providers, idle behavior | M |
| F-16 | Web panel diagnostics: history, API usage, temperature, uptime, connection status, logs, restart, version | S |
| F-17 | Flight history logging in SQLite | S |
| F-18 | Future: themes, silhouettes, statistics, rare-aircraft alerts, multi-flight view, Home Assistant / Apple Home, more panels, local ADS-B receiver, remote updates | L |

## Non-functional

| ID | Requirement | Pri |
|---|---|---|
| N-01 | Boot to working display unattended after power-on: Pi boot → Wi-Fi → display init → tracking → web UI | M |
| N-02 | Recover automatically from Wi-Fi/internet loss, API timeouts, rate limits, bad responses, crashes, reboots, power loss | M |
| N-03 | 24/7 continuous operation; thermal stability inside enclosure | M |
| N-04 | Minimize microSD writes | M |
| N-05 | Credentials never in git; secrets file permissions restricted | M |
| N-06 | Web UI LAN-only; never exposed to the internet; no paid cloud hosting | M |
| N-07 | Single external power cord in the finished device; electrical safety (fusing, earthing, insulation, strain relief, ventilation) | M |
| N-08 | Ready-made enclosure; no 3D-printed parts; matte black with smoked acrylic front if practical | M |
| N-09 | Prefer free data sources; no paid subscription without Scott's approval | M |
| N-10 | Modular, minimal dependencies, testable without hardware or live API calls | M |
| N-11 | Looks like a commercially manufactured product | M |
