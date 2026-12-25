"""Choosing which aircraft to show: filters, closest-first ordering, and anti-flicker rules.

Pure functions plus one small stateful :class:`Selector`; no network, no clock calls (the caller
passes ``now``), so everything is unit-tested with synthetic aircraft.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .config import TrackingConfig
from .geo import haversine_miles, initial_bearing_deg


def _angle(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180.0 else d
from .models import Aircraft, Route

# D-010: a database route is shown only if the aircraft is plausibly between its airports:
# (aircraft->origin + aircraft->destination) <= ROUTE_DETOUR_FACTOR * (origin->destination) + slack.
ROUTE_DETOUR_FACTOR = 1.25
ROUTE_DETOUR_SLACK_MI = 50.0
# Direction check: hide only clearly reversed routes. Around ORD/MDW aircraft are vectored, so the
# track often points nowhere near either airport; only hide when the aircraft is flying almost
# straight at the origin (within 30 deg, more than 10 mi out) AND almost directly away from the
# destination (more than 120 deg off).
TOWARD_ORIGIN_DEG = 30.0
AWAY_FROM_DEST_DEG = 120.0
ORIGIN_NEAR_MI = 10.0


_AIRLINE_CALLSIGN = re.compile(r"^([A-Z]{3})\d[0-9A-Z]{0,4}$")
ROTORCRAFT = "A7"


def is_commercial(a: Aircraft, exclude_operators=()) -> bool:
    """Airline flight: ICAO 3-letter operator prefix + flight number (UAL1544, SKW5432, FDX12).

    Excludes N-number/registration callsigns (N172SP), military (provider flag), helicopters
    (emitter category A7) and the listed business-jet operators. No callsign -> not commercial.
    """
    if a.military or (a.category or "").upper() == ROTORCRAFT:
        return False
    m = _AIRLINE_CALLSIGN.match((a.callsign or "").strip().upper())
    return bool(m) and m.group(1) not in exclude_operators


def airline_codes(entries) -> frozenset[str]:
    """Allowlist entries -> ICAO callsign codes. 3 letters are used as given; 2-character IATA codes
    ("UA") are looked up in the airline index. Unknown entries are ignored (logged by the app)."""
    from .logos import logo_index

    by_iata = {}
    for icao, rec in logo_index().items():
        if rec.get("iata"):
            by_iata.setdefault(rec["iata"].upper(), icao)
    out = set()
    for e in entries:
        e = e.strip().upper()
        if len(e) == 3 and e.isalpha():
            out.add(e)
        elif len(e) == 2 and e in by_iata:
            out.add(by_iata[e])
    return frozenset(out)


def callsign_airline(a: Aircraft) -> str | None:
    m = _AIRLINE_CALLSIGN.match((a.callsign or "").strip().upper())
    return m.group(1) if m else None


@dataclass(frozen=True)
class Candidate:
    aircraft: Aircraft
    distance_mi: float
    bearing_deg: float


def candidates(aircraft: list[Aircraft], home_lat: float, home_lon: float,
               tracking: TrackingConfig) -> list[Candidate]:
    """Aircraft that pass every filter, closest first."""
    out = []
    cats = set(tracking.categories)
    allowed = airline_codes(tracking.airlines) if tracking.airlines else None
    blocked = airline_codes(tracking.exclude_airlines)
    for a in aircraft:
        if a.seen_pos_s is not None and a.seen_pos_s > tracking.stale_after_seconds:
            continue
        if a.on_ground and not tracking.include_ground:
            continue
        if not a.on_ground and a.altitude_ft is not None and not (
                tracking.min_altitude_ft <= a.altitude_ft <= tracking.max_altitude_ft):
            continue
        if cats and (a.category or "").upper() not in cats:
            continue
        if a.military and not tracking.include_military:
            continue
        if tracking.commercial_only and not is_commercial(a, tracking.exclude_operators):
            continue
        if (allowed is not None or blocked) and (
                (allowed is not None and callsign_airline(a) not in allowed) or callsign_airline(a) in blocked):
            continue
        d = haversine_miles(home_lat, home_lon, a.lat, a.lon)
        if d > tracking.radius_miles:
            continue
        out.append(Candidate(a, d, initial_bearing_deg(home_lat, home_lon, a.lat, a.lon)))
    out.sort(key=lambda c: (c.distance_mi, c.aircraft.hex))
    return out


class Selector:
    """Keeps the shown aircraft stable.

    * The current aircraft stays for at least ``min_dwell_seconds`` while it is still a candidate.
    * After that, another aircraft takes over only if it is ``switch_hysteresis_miles`` closer.
    * If the current aircraft leaves the candidate list, the closest one is shown at once.
    """

    def __init__(self, tracking: TrackingConfig):
        self.tracking = tracking
        self.current: str | None = None
        self.since: float = 0.0
        self.switches = 0

    def choose(self, cands: list[Candidate], now: float) -> Candidate | None:
        if not cands:
            self.current = None
            return None
        best = cands[0]
        cur = next((c for c in cands if c.aircraft.hex == self.current), None)
        if cur is not None:
            dwell_done = now - self.since >= self.tracking.min_dwell_seconds
            much_closer = best.distance_mi < cur.distance_mi - self.tracking.switch_hysteresis_miles
            if not (dwell_done and much_closer):
                return cur
        if best.aircraft.hex != self.current:
            if self.current is not None:
                self.switches += 1
            self.current, self.since = best.aircraft.hex, now
        return best


def route_problem(aircraft: Aircraft, origin: tuple[float, float] | None,
                  destination: tuple[float, float] | None) -> str | None:
    """D-010 sanity check. None = plausible, otherwise a short reason."""
    if origin is None or destination is None:
        return "no airport coordinates"
    od = haversine_miles(*origin, *destination)
    to_o = haversine_miles(aircraft.lat, aircraft.lon, *origin)
    via = to_o + haversine_miles(aircraft.lat, aircraft.lon, *destination)
    if via > ROUTE_DETOUR_FACTOR * od + ROUTE_DETOUR_SLACK_MI:
        return f"off the route ({via - od:.0f} mi detour)"
    t = aircraft.track_deg
    if t is not None and not aircraft.on_ground and to_o > ORIGIN_NEAR_MI:
        b_o = initial_bearing_deg(aircraft.lat, aircraft.lon, *origin)
        b_d = initial_bearing_deg(aircraft.lat, aircraft.lon, *destination)
        if _angle(t, b_o) <= TOWARD_ORIGIN_DEG and _angle(t, b_d) > AWAY_FROM_DEST_DEG:
            return "flying back toward the origin (route reversed?)"
    return None


def route_is_plausible(aircraft: Aircraft, origin, destination) -> bool:
    return route_problem(aircraft, origin, destination) is None


Stop = tuple  # (Airport, (lat, lon) | None)

# Multi-leg flight numbers (e.g. PHX-ORD-MSN): the stop where legs join must be this close for
# altitude/climb/descent to tell which leg we are on.
CONNECTION_NEAR_MI = 60.0


def _code(ap: Airport | None) -> str:
    return (ap and (ap.iata or ap.icao)) or "?"


def _climb_or_descent(a: Aircraft) -> int:
    """+1 climbing, -1 descending, 0 level/unknown (same ±300 fpm deadband as status.py)."""
    if a.vertical_rate_fpm is None:
        return 0
    return 1 if a.vertical_rate_fpm >= 300 else -1 if a.vertical_rate_fpm <= -300 else 0


def choose_leg(aircraft: Aircraft, stops: list[Stop]) -> tuple[int | None, str]:
    """Index i of the leg stops[i] -> stops[i+1] the aircraft is flying, or None with a reason.

    Never guesses (F-09): a leg is chosen only if it is the only plausible one, or if the aircraft
    is near the connecting airport and clearly arriving there (descending, or heading at it) or
    leaving it (climbing, or heading away)."""
    plausible = [i for i in range(len(stops) - 1)
                 if route_problem(aircraft, stops[i][1], stops[i + 1][1]) is None]
    if not plausible:
        return None, "no leg fits the aircraft"
    if len(plausible) == 1:
        return plausible[0], "only leg that fits"
    for i in range(1, len(stops) - 1):              # connecting airports
        c = stops[i][1]
        if c is None or (i - 1) not in plausible or i not in plausible:
            continue
        if haversine_miles(aircraft.lat, aircraft.lon, *c) > CONNECTION_NEAR_MI:
            continue
        vs = _climb_or_descent(aircraft)
        if vs < 0:
            return i - 1, f"descending toward {_code(stops[i][0])}"
        if vs > 0:
            return i, f"climbing out of {_code(stops[i][0])}"
        if aircraft.track_deg is not None:
            off = _angle(aircraft.track_deg, initial_bearing_deg(aircraft.lat, aircraft.lon, *c))
            if off <= 60:
                return i - 1, f"heading to {_code(stops[i][0])}"
            if off >= 120:
                return i, f"heading away from {_code(stops[i][0])}"
    return None, "can't tell which leg"


def route_verdict(aircraft: Aircraft, route: Route | None, coords,
                  stops: list[Stop] | tuple = ()) -> tuple[Route | None, str]:
    """(route to show or None, reason). Reasons are for logs and `list`, never shown on the panel.

    ``stops`` (all airports of a multi-leg flight number, in order) takes precedence when it has 3+."""
    if stops and len(stops) > 2:
        names = "-".join(_code(ap) for ap, _ in stops)
        i, why = choose_leg(aircraft, list(stops))
        if i is None:
            return None, f"hidden: multi-leg {names}, {why}"
        leg = Route(stops[i][0], stops[i + 1][0])
        return leg, f"shown leg {_code(leg.origin)}->{_code(leg.destination)} of {names} ({why})"
    if route is None or (route.origin is None and route.destination is None):
        return None, "no route in the databases"
    if route.origin is None or route.destination is None:
        return None, "route incomplete"
    problem = route_problem(aircraft, *coords)
    return (None, f"hidden: {problem}") if problem else (route, "shown")


def checked_route(aircraft: Aircraft, route: Route | None, coords, stops=()) -> Route | None:
    return route_verdict(aircraft, route, coords, stops)[0]
