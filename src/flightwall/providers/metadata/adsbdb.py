"""ADSBDB metadata (https://github.com/mrjackwills/adsbdb): aircraft by ICAO hex, route by callsign.

``GET https://api.adsbdb.com/v0/aircraft/{hex}?callsign={cs}`` returns ``response.aircraft`` and,
when the callsign is known, ``response.flightroute``. Unknown -> HTTP 404. Results are cached in
memory (aircraft 30 days, routes 24 h, misses 6 h, D-009) so each aircraft costs one request.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from ...models import AircraftInfo, Airline, Airport, Route
from .. import ProviderError, RateLimited

BASE = "https://api.adsbdb.com/v0"
TTL_AIRCRAFT = 30 * 86400
TTL_ROUTE = 86400
TTL_MISS = 6 * 3600


@dataclass(frozen=True)
class Metadata:
    info: AircraftInfo | None = None
    airline: Airline | None = None
    route: Route | None = None
    route_coords: tuple[tuple[float, float] | None, tuple[float, float] | None] = (None, None)
    route_source: str | None = None
    route_stops: tuple = ()                   # all airports, in order, for multi-leg flight numbers


def _s(v) -> str | None:
    return v.strip() or None if isinstance(v, str) else None


def _title(v: str | None) -> str | None:
    """ADSBDB uses mixed case already; only fix ALL-CAPS strings."""
    if v and v.isupper() and len(v) > 4:
        return v.title()
    return v


def _airport(d) -> tuple[Airport | None, tuple[float, float] | None]:
    if not isinstance(d, dict):
        return None, None
    ap = Airport(iata=_s(d.get("iata_code")), icao=_s(d.get("icao_code")), city=_s(d.get("municipality")))
    try:
        coords = (float(d["latitude"]), float(d["longitude"]))
    except (KeyError, TypeError, ValueError):
        coords = None
    return ap, coords


def parse(data) -> Metadata:
    resp = data.get("response") if isinstance(data, dict) else None
    if not isinstance(resp, dict):
        return Metadata()
    info = None
    a = resp.get("aircraft")
    if isinstance(a, dict):
        info = AircraftInfo(manufacturer=_title(_s(a.get("manufacturer"))), model=_s(a.get("type")),
                            registration=_s(a.get("registration")), owner=_s(a.get("registered_owner")))
    airline = route = None
    coords: tuple = (None, None)
    fr = resp.get("flightroute")
    if isinstance(fr, dict):
        al = fr.get("airline")
        if isinstance(al, dict):
            airline = Airline(icao=_s(al.get("icao")), iata=_s(al.get("iata")), name=_s(al.get("name")))
        o, oc = _airport(fr.get("origin"))
        d, dc = _airport(fr.get("destination"))
        m, mc = _airport(fr.get("midpoint"))        # present for some multi-leg flight numbers
        if o or d:
            route, coords = Route(o, d), (oc, dc)
            if m and o and d:
                stops = ((o, oc), (m, mc), (d, dc))
                return Metadata(info, airline, route, coords, "adsbdb", stops)
    return Metadata(info, airline, route, coords, "adsbdb" if route else None)


class AdsbdbClient:
    def __init__(self, timeout: float = 5.0, session=None, clock=time.monotonic):
        self.timeout = timeout
        self._session = session
        self._clock = clock
        self._cache: dict[tuple[str, str], tuple[float, Metadata]] = {}
        self.requests_made = 0

    @property
    def session(self):
        if self._session is None:
            import requests

            from ..positions.readsb import USER_AGENT

            self._session = requests.Session()
            self._session.headers["User-Agent"] = USER_AGENT
        return self._session

    def lookup(self, hex_: str, callsign: str | None) -> Metadata:
        key = (hex_.lower(), (callsign or "").strip().upper())
        hit = self._cache.get(key)
        now = self._clock()
        if hit and hit[0] > now:
            return hit[1]
        md, ttl = self._fetch(*key)
        self._cache[key] = (now + ttl, md)
        return md

    def _fetch(self, hex_: str, callsign: str) -> tuple[Metadata, float]:
        import requests

        url = f"{BASE}/aircraft/{hex_}"
        params = {"callsign": callsign} if callsign else None
        self.requests_made += 1
        try:
            r = self.session.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as e:
            raise ProviderError(f"adsbdb: {type(e).__name__}") from e
        if r.status_code == 404:
            if callsign:  # aircraft unknown; the route may still be known
                return self._route_only(callsign)
            return Metadata(), TTL_MISS
        if r.status_code == 429:
            raise RateLimited()
        if r.status_code != 200:
            raise ProviderError(f"adsbdb: HTTP {r.status_code}")
        md = parse(r.json())
        return md, (TTL_ROUTE if md.route else TTL_MISS if not md.info else TTL_ROUTE)

    def _route_only(self, callsign: str) -> tuple[Metadata, float]:
        import requests

        self.requests_made += 1
        try:
            r = self.session.get(f"{BASE}/callsign/{callsign}", timeout=self.timeout)
        except requests.RequestException as e:
            raise ProviderError(f"adsbdb: {type(e).__name__}") from e
        if r.status_code != 200:
            return Metadata(), TTL_MISS
        return parse(r.json()), TTL_ROUTE
