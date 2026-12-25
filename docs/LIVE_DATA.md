# Live flight data on the Pi (Phase 5)

What runs: `python -m flightwall run` polls adsb.fi every 5 s for aircraft within the radius
of your home (adsb.lol takes over after 3 failures in a row, or at once if adsb.fi refuses access, and
adsb.fi is retried every 5 min; adsb.lol is polled only every 3 min because of its daily quota),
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

## If `list` says "access refused (HTTP 403)"

Your config was created before 2026-12-11 and still names airplanes.live. Switch it to adsb.fi:

```
sed -i 's/^position = "airplanes_live".*/position = "adsb_fi"/' config/flightwall.toml
```

## Why a flight shows "ROUTE NOT AVAILABLE"

Routes come from crowd-sourced callsign databases: ADSBDB first, then adsb.lol (D-028). A route
is left off when neither database knows the callsign, or when it doesn't fit the aircraft
(D-010): more than a 25 % + 50 mi detour, or flying straight back toward the origin and directly
away from the destination. `list` prints the reason for every flight in range:

```
Routes (databases: ADSBDB, then adsb.lol):
  UAL1544  ORD -> LAX   track 271  shown [adsbdb]
  SKW5432  -            track 093  no route in the databases
  AAL1234  PHX -> ORD   track 041 -1200fpm  shown leg PHX->ORD of PHX-ORD-MSN (descending toward ORD)
```

Some flight numbers fly several legs in a day (PHX → ORD → MSN). Only the leg being flown is shown:
near the connecting airport, descending means arriving there and climbing means leaving. If it
can't tell, the route is hidden rather than guessed (D-030).

The live log shows the same reason each time a new aircraft appears (`journalctl -u flightwall -f`),
tagged so it can be counted:

```
journalctl -u flightwall -o cat | grep -o '\[route:[a-z-]*\]' | sort | uniq -c | sort -rn
```

`shown`, `no-route` (neither database knows the flight), `no-route-cap` (adsb.lol's daily lookup
budget was used up), `hidden-detour`, `hidden-direction`, `hidden-multileg`, `incomplete`.

By default (`prefer_flights_with_route = true`, D-033) the wall skips flights without a route and
shows the closest one that has one; if no flight in range has a route it shows the closest anyway.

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
- `airlines = []`: empty shows every airline. To show only some, list their callsign codes or IATA
  codes, e.g. `airlines = ["UA", "AA", "SKW", "ENY", "RPA"]`. Regional flights (United Express,
  American Eagle, Delta Connection) use the regional carrier's own code: SKW SkyWest, ENY Envoy,
  RPA Republic, JIA PSA, EDV Endeavor, GJS GoJet, ASH Mesa, AWI Air Wisconsin, QXE Horizon. SkyWest
  flies for United, American, Delta and Alaska, so "SKW" brings in all of them.
- `exclude_airlines = []`: the opposite, never show these (e.g. `["FDX", "UPS"]`). If both are set,
  an airline must be in `airlines` and not in `exclude_airlines`.
- Which airlines has the wall shown? (since the last reboot)
  `journalctl -u flightwall -o cat | grep -o 'showing [A-Z0-9]*' | awk '{print $2}' | sed -E 's/[0-9]+[A-Z]*$//' | sort | uniq -c | sort -rn`
- Switching: the display checks every 5 s (`poll_interval_seconds`); a flight at least 0.5 mi closer
  takes over once the current one has been up 10 s (`min_dwell_seconds`), so within about 15 s.
- `radius_miles = 15`, `min_altitude_ft = 0`, `max_altitude_ft = 45000`, `include_ground = false`,
  `stale_after_seconds = 30`.

## Data sources and limits

Checked 2026-12-11 (D-027):

- **adsb.fi** `GET https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{nm}`: free, no key,
  1 request/s (we use one per 5 s), personal non-commercial use only, must credit adsb.fi
  (<https://adsb.fi>). Error responses count toward a temporary IP block, hence the back-off.
- **adsb.lol** `GET https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}`: fallback for positions and second
  route source. 500 requests/day per IP without a key: positions every 3 min when needed, at most
  150 route lookups a day. With a free key (<https://www.adsb.lol/request>, 1,000/day): positions
  every 150 s and 400 route lookups a day. Save the key without it showing on screen:
  ```
  sudo mkdir -p /etc/flightwall
  read -rsp "Paste key, then Return: " K && echo "ADSBLOL_API_KEY=$K" | sudo tee /etc/flightwall/secrets.env >/dev/null; unset K; echo
  sudo chmod 600 /etc/flightwall/secrets.env && sudo systemctl restart flightwall
  journalctl -u flightwall -n 20 -o cat | grep "adsb.lol key"
  ```
- **airplanes.live**: closed its public API to non-feeders in August 2026 (HTTP 403). Selectable
  with `position = "airplanes_live"` only if you ever feed it with your own receiver.
- ADSBDB `GET /v0/aircraft/{hex}?callsign=`: about one request per new aircraft; results cached in
  memory (aircraft 30 days, routes 24 h, unknown 6 h). The cache resets when the service restarts;
  a SQLite cache is planned with the web panel (D-009).
