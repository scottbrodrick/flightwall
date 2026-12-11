# Live flight data on the Pi (Phase 5)

What runs: `python -m flightwall run` polls airplanes.live every 8 s for aircraft within the radius
of your home (adsb.lol takes over after 3 failures in a row and the primary is retried every 5 min),
keeps only commercial flights (D-025), picks the closest one (a new aircraft must be 0.5 mi closer
and the current one must have been shown 20 s before it switches), looks up aircraft type, airline
and route in ADSBDB (cached in memory), hides any route that doesn't fit the aircraft's position
(D-010), and draws Layout A. With nothing in range it shows the clock; after 60 s with no data at
all the clock's bottom line reads `NO DATA - CHECKING CONNECTION`. Brightness drops to the night
level between 22:00 and 06:30.

Your home location lives only in `config/flightwall.toml` on the Pi. Git ignores that file, so it
is never committed or pushed.

## Step by step (from the Mac)

1. **Get your coordinates.** On the Mac open <https://maps.google.com>, find your house, right-click
   (two-finger click) exactly on the roof. The first line of the menu is two numbers such as
   `41.75081, -88.15349`. Click that line once: Google copies it.
2. **Connect to the Pi.** Open Terminal and type `ssh bashless@flightwall.local`, press Return.
3. **Get the new code.** Type `cd ~/flightwall && git pull`, press Return.
4. **Save your location.** Type `.venv/bin/python -m flightwall set-home "` then press Cmd+V to paste
   the coordinates, type the closing `"`, press Return. It answers `Saved home location ...`.
5. **Check what's overhead (no panels needed).** `.venv/bin/python -m flightwall list`
   prints every aircraft near you; a `*` marks the ones that pass the filters, and the last lines show
   what the panels would display.
6. **Try it on the panels.** `sudo .venv/bin/python -m flightwall run`. Watch for a minute or two;
   Ctrl+C stops it and clears the panels.
7. **Make it start by itself.** `sudo tools/pi/install-service.sh`. From now on it starts at every
   boot and restarts if it ever crashes.

## Everyday commands (on the Pi, in ~/flightwall)

| Command | What it does |
|---|---|
| `sudo systemctl status flightwall` | Is it running? (q to exit) |
| `journalctl -u flightwall -f` | Live log: which aircraft, provider errors (Ctrl+C to stop watching) |
| `sudo systemctl stop flightwall` | Stop it (needed before `panel_test`) |
| `sudo systemctl start flightwall` | Start it again |
| `sudo systemctl restart flightwall` | Pick up config changes or new code after `git pull` |
| `sudo tools/pi/install-service.sh --remove` | Remove the service |
| `nano config/flightwall.toml` | Change radius, filters, brightness (then restart) |

## Filters (`[tracking]` in config/flightwall.toml)

- `commercial_only = true`: only callsigns made of an ICAO airline code and a flight number
  (UAL1544, SKW5432, FDX12). Private planes (N-number callsigns), military and helicopters are hidden,
  as are business-jet operators listed in `exclude_operators` (NetJets EJA, Flexjet LXJ, VistaJet VJT,
  Executive Jet Management EJM, XOJET XOJ). Set `false` to see all traffic.
- `radius_miles = 5`, `min_altitude_ft = 0`, `max_altitude_ft = 45000`, `include_ground = false`,
  `stale_after_seconds = 30`.

## Data sources and limits

- airplanes.live `GET /v2/point/{lat}/{lon}/{nm}`: free, no key, non-commercial use, 1 request/s
  limit (we use one per 8 s).
- adsb.lol same API: fallback only.
- ADSBDB `GET /v0/aircraft/{hex}?callsign=`: about one request per new aircraft; results cached in
  memory (aircraft 30 days, routes 24 h, unknown 6 h). The cache resets when the service restarts;
  a SQLite cache is planned with the web panel (D-009).
