"""Point/radius queries against readsb-style JSON APIs (adsb.fi, adsb.lol, airplanes.live).

All return ``{"ac": [...], "now": ...}`` (some older endpoints use ``"aircraft"``) with readsb
aircraft fields (hex, flight, r, t, desc, ownOp, alt_baro, gs, track, baro_rate, geom_rate, lat,
lon, seen_pos, category, dbFlags). Access rules checked 2026-12-11 (D-027):

* adsb.fi ``/api/v3/lat/{lat}/lon/{lon}/dist/{nm}``: no key, 1 request/s, max 250 nm, personal
  non-commercial use, cite adsb.fi (https://github.com/adsbfi/opendata). Error responses count
  toward a temporary IP block, so we back off on errors.
* adsb.lol ``/v2/point/{lat}/{lon}/{nm}``: 500 requests/day per IP without a key, 1,000/day with
  a free key sent as ``x-api-key`` (https://www.adsb.lol/docs/open-data/free-adsb-api).
* airplanes.live: feeder-only since August 2026 (HTTP 403 for everyone else).
"""
from __future__ import annotations

import math
from typing import Any

from ...models import Aircraft
from .. import AccessDenied, ProviderError, RateLimited

ADSB_FI = "https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{nm}"
ADSB_LOL = "https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}"
AIRPLANES_LIVE = "https://api.airplanes.live/v2/point/{lat}/{lon}/{nm}"
USER_AGENT = "flightwall/0.1 (personal LED display)"


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _str(v: Any) -> str | None:
    if not isinstance(v, str):
        return None
    v = v.strip()
    return v or None


def parse_aircraft(rec: dict) -> Aircraft | None:
    """One readsb record -> Aircraft, or None if it has no usable position."""
    hex_ = _str(rec.get("hex"))
    lat, lon = _num(rec.get("lat")), _num(rec.get("lon"))
    if not hex_ or lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    alt = rec.get("alt_baro")
    on_ground = alt == "ground"
    alt_ft = None if on_ground else _num(alt)
    rate = _num(rec.get("baro_rate"))
    if rate is None:
        rate = _num(rec.get("geom_rate"))
    flags = rec.get("dbFlags")
    military = isinstance(flags, int) and bool(flags & 1)
    return Aircraft(
        hex=hex_.lower().lstrip("~"),
        lat=lat,
        lon=lon,
        callsign=_str(rec.get("flight")),
        registration=_str(rec.get("r")),
        type_code=_str(rec.get("t")),
        altitude_ft=int(alt_ft) if alt_ft is not None else None,
        ground_speed_kt=_num(rec.get("gs")),
        track_deg=_num(rec.get("track")),
        vertical_rate_fpm=int(rate) if rate is not None else None,
        on_ground=on_ground,
        category=_str(rec.get("category")),
        military=military,
        seen_pos_s=_num(rec.get("seen_pos")),
        description=_str(rec.get("desc")),
        operator=_str(rec.get("ownOp")),
    )


def parse_response(data: Any) -> list[Aircraft]:
    if not isinstance(data, dict):
        raise ProviderError("unexpected response shape")
    recs = data.get("ac") if "ac" in data else data.get("aircraft")
    if not isinstance(recs or [], list):
        raise ProviderError("unexpected response shape")
    out = []
    for rec in recs or []:
        if isinstance(rec, dict):
            a = parse_aircraft(rec)
            if a is not None:
                out.append(a)
    return out


class ReadsbPointProvider:
    """``url_template`` has {lat}, {lon}, {nm}. ``min_interval_s`` keeps us inside the daily quota."""

    def __init__(self, name: str, url_template: str, timeout: float = 5.0, session=None,
                 min_interval_s: float = 0, api_key: str | None = None):
        self.name = name
        self.url_template = url_template
        self.timeout = timeout
        self._session = session
        self.min_interval_s = min_interval_s
        self.api_key = api_key
        self.requests_made = 0

    @property
    def session(self):
        if self._session is None:
            import requests

            self._session = requests.Session()
            self._session.headers["User-Agent"] = USER_AGENT
            if self.api_key:
                self._session.headers["x-api-key"] = self.api_key
        return self._session

    def fetch(self, lat: float, lon: float, radius_nm: float) -> list[Aircraft]:
        import requests

        radius = max(1, min(250, int(math.ceil(radius_nm))))
        url = self.url_template.format(lat=f"{lat:.4f}", lon=f"{lon:.4f}", nm=radius)
        self.requests_made += 1
        try:
            r = self.session.get(url, timeout=self.timeout)
        except requests.RequestException as e:
            raise ProviderError(f"{self.name}: {type(e).__name__}") from e
        if r.status_code == 429:
            raise RateLimited(_num(r.headers.get("Retry-After")))
        if r.status_code in (401, 403):
            raise AccessDenied(f"{self.name}: access refused (HTTP {r.status_code})")
        if r.status_code != 200:
            raise ProviderError(f"{self.name}: HTTP {r.status_code}")
        try:
            data = r.json()
        except ValueError as e:
            raise ProviderError(f"{self.name}: invalid JSON") from e
        return parse_response(data)
