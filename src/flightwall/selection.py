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
# Direction check: a route is reversed/wrong if the aircraft is flying back toward the origin
# (track within 45 deg of the bearing to it, more than 10 mi out) and away from the destination.
TOWARD_ORIGIN_DEG = 45.0
AWAY_FROM_DEST_DEG = 90.0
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


def route_is_plausible(aircraft: Aircraft, origin: tuple[float, float] | None,
                       destination: tuple[float, float] | None) -> bool:
    """D-010 sanity check. Unknown airport coordinates -> cannot check -> not plausible."""
    if origin is None or destination is None:
        return False
    od = haversine_miles(*origin, *destination)
    to_o = haversine_miles(aircraft.lat, aircraft.lon, *origin)
    via = to_o + haversine_miles(aircraft.lat, aircraft.lon, *destination)
    if via > ROUTE_DETOUR_FACTOR * od + ROUTE_DETOUR_SLACK_MI:
        return False
    t = aircraft.track_deg
    if t is not None and not aircraft.on_ground and to_o > ORIGIN_NEAR_MI:
        toward_origin = _angle(t, initial_bearing_deg(aircraft.lat, aircraft.lon, *origin)) <= TOWARD_ORIGIN_DEG
        away_from_dest = _angle(t, initial_bearing_deg(aircraft.lat, aircraft.lon, *destination)) > AWAY_FROM_DEST_DEG
        if toward_origin and away_from_dest:
            return False
    return True


def checked_route(aircraft: Aircraft, route: Route | None, coords) -> Route | None:
    if route is None or route.origin is None or route.destination is None:
        return None
    return route if route_is_plausible(aircraft, *coords) else None
