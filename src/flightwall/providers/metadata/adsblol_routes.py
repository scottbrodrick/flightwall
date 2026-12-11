"""Second route source: adsb.lol's route lookup (``GET https://api.adsb.lol/api/0/route/{callsign}``).

Used only when ADSBDB has no route for a callsign. Response (best known shape, not yet seen live
from this project; parsed defensively): ``{"callsign": "UAL1544", "airport_codes": "KORD-KLAX",
"_airports": [{"iata": "ORD", "icao": "KORD", "location": "Chicago", "lat": 41.97, "lon": -87.90},
...], "plausible": true}``. First airport = origin, last = destination. Requests count toward the
adsb.lol daily quota (500/day without a key), so lookups are cached and capped per day.
"""
from __future__ import annotations

import os
import time

from ...models import Airport, Route
from .. import ProviderError, RateLimited

URL = "https://api.adsb.lol/api/0/route/{callsign}"
TTL_HIT = 86400
TTL_MISS = 6 * 3600
DAILY_CAP = 150          # leaves most of adsb.lol's 500/day for the position fallback


def _s(v) -> str | None:
    return v.strip() or None if isinstance(v, str) else None


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _airport(d: dict) -> tuple[Airport, tuple[float, float] | None]:
    lat = _num(d.get("lat", d.get("latitude")))
    lon = _num(d.get("lon", d.get("lng", d.get("longitude"))))
    ap = Airport(iata=_s(d.get("iata")), icao=_s(d.get("icao")), city=_s(d.get("location")) or _s(d.get("city")))
    return ap, ((lat, lon) if lat is not None and lon is not None else None)


def parse(data) -> tuple[Route | None, tuple]:
    if isinstance(data, list):                      # routeset-style list
        data = data[0] if data else None
    if not isinstance(data, dict):
        return None, (None, None)
    aps = [a for a in (data.get("_airports") or []) if isinstance(a, dict)]
    if len(aps) < 2 or data.get("plausible") is False:
        return None, (None, None)
    (o, oc), (d, dc) = _airport(aps[0]), _airport(aps[-1])
    if not (o.iata or o.icao) or not (d.iata or d.icao):
        return None, (None, None)
    return Route(o, d), (oc, dc)


class AdsblolRouteClient:
    def __init__(self, timeout: float = 5.0, session=None, clock=time.monotonic, daily_cap: int = DAILY_CAP):
        self.timeout = timeout
        self._session = session
        self._clock = clock
        self.daily_cap = daily_cap
        self._cache: dict[str, tuple[float, tuple]] = {}
        self._day_start = clock()
        self._used = 0
        self.requests_made = 0

    @property
    def session(self):
        if self._session is None:
            import requests

            from ..positions.readsb import USER_AGENT

            self._session = requests.Session()
            self._session.headers["User-Agent"] = USER_AGENT
            key = os.environ.get("ADSBLOL_API_KEY", "").strip()
            if key:
                self._session.headers["x-api-key"] = key
        return self._session

    def lookup(self, callsign: str | None) -> tuple[Route | None, tuple]:
        cs = (callsign or "").strip().upper()
        if not cs:
            return None, (None, None)
        now = self._clock()
        hit = self._cache.get(cs)
        if hit and hit[0] > now:
            return hit[1]
        if now - self._day_start >= 86400:
            self._day_start, self._used = now, 0
        if self._used >= self.daily_cap:
            return None, (None, None)            # budget spent: no lookup, not cached
        self._used += 1
        self.requests_made += 1
        import requests

        try:
            r = self.session.get(URL.format(callsign=cs), timeout=self.timeout)
        except requests.RequestException as e:
            raise ProviderError(f"adsb.lol routes: {type(e).__name__}") from e
        if r.status_code == 429:
            raise RateLimited()
        if r.status_code in (404, 204) or (r.status_code in (200, 201) and not r.content):
            result = (None, (None, None))
        elif r.status_code in (200, 201):
            try:
                result = parse(r.json())
            except ValueError:
                result = (None, (None, None))
        else:
            raise ProviderError(f"adsb.lol routes: HTTP {r.status_code}")
        self._cache[cs] = (now + (TTL_HIT if result[0] else TTL_MISS), result)
        return result
