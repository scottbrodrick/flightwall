"""Live tracking: poll positions, pick the aircraft, look up metadata, build the DisplayState.

:class:`Tracker` holds all the logic and takes its providers and clock from the caller, so it is
tested with fakes. The command line (``python -m flightwall``) lives in ``__main__.py``.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, time as dtime

from .config import Config
from .geo import miles_to_nm
from .logos import logo_index
from .models import AircraftInfo, Airline, DisplayState
from .providers import AccessDenied, ProviderError, RateLimited
from .providers.metadata.adsbdb import Metadata
from dataclasses import replace

from .selection import Candidate, Selector, candidates, route_verdict
from .status import classify_phase

log = logging.getLogger("flightwall")

FAILOVER_AFTER = 3            # consecutive primary failures before using the fallback provider
PRIMARY_RETRY_S = 300         # while on the fallback, try the primary again this often
MAX_BACKOFF_S = 60
DEGRADED_AFTER_S = 60         # no good data for this long -> show "no data" on the idle screen
METADATA_RETRY_S = 120        # after a metadata error, don't ask again for that aircraft this soon
ROUTE_LOOKUPS_PER_POLL = 3    # D-033: new aircraft looked up per poll when preferring routed flights
ROUTE_MEMO_S = 600            # remember each aircraft's metadata this long (clients cache longer)


def route_category(why: str, capped: bool = False) -> str:
    """Short, countable reason for logs: shown | no-route | no-route-cap | hidden-detour |
    hidden-direction | hidden-multileg | hidden-coords | incomplete."""
    if why.startswith("shown"):
        return "shown"
    if why.startswith("no route"):
        return "no-route-cap" if capped else "no-route"
    if why == "route incomplete":
        return "incomplete"
    if "multi-leg" in why:
        return "hidden-multileg"
    if "detour" in why:
        return "hidden-detour"
    if "toward the origin" in why:
        return "hidden-direction"
    return "hidden-coords"


def _tidy(text: str | None) -> str | None:
    """Provider strings are often ALL CAPS ("BOEING 737-800"); make them readable."""
    if not text:
        return None
    return text.title() if text.isupper() else text


def airline_from_callsign(callsign: str | None) -> Airline | None:
    """Airline from the callsign prefix, only for airlines in our logo index (real, curated data)."""
    cs = (callsign or "").strip().upper()
    if len(cs) > 3 and cs[:3].isalpha() and cs[3].isdigit():
        rec = logo_index().get(cs[:3])
        if rec:
            return Airline(icao=cs[:3], iata=rec.get("iata"), name=rec.get("name"))
    return None


def with_second_route(md: Metadata | None, c: Candidate, routes) -> Metadata | None:
    """If ADSBDB had no complete route, ask the second source (adsb.lol). Errors are not fatal."""
    md = md or Metadata()
    r = md.route
    if routes is None or (r and r.origin and r.destination):
        return md
    try:
        route, coords, stops = routes.lookup(c.aircraft.callsign)
    except ProviderError as e:
        log.warning("route lookup for %s failed: %s", c.aircraft.callsign, e)
        return md
    if not route:
        return md
    return replace(md, route=route, route_coords=coords, route_source="adsb.lol", route_stops=stops)


def build_state(c: Candidate, md: Metadata | None) -> DisplayState:
    """Combine position + metadata. Nothing is guessed: each field comes from a named source."""
    a = c.aircraft
    md = md or Metadata()
    info = md.info or AircraftInfo()
    if not (info.model or info.manufacturer) and a.description:
        info = AircraftInfo(model=_tidy(a.description), registration=info.registration, owner=info.owner)
    if not info.owner and a.operator:
        info = AircraftInfo(info.manufacturer, info.model, info.registration, _tidy(a.operator))
    airline = md.airline if md.airline and md.airline.name else None
    airline = airline or airline_from_callsign(a.callsign)
    route, _ = route_verdict(a, md.route, md.route_coords, md.route_stops)
    return DisplayState(
        aircraft=a,
        distance_mi=c.distance_mi,
        bearing_deg=c.bearing_deg,
        phase=classify_phase(a.altitude_ft, a.vertical_rate_fpm, a.on_ground),
        info=info,
        airline=airline,
        route=route,
    )


@dataclass
class Status:
    provider: str | None = None
    last_ok: float | None = None
    last_error: str | None = None
    in_range: int = 0
    seen: int = 0


class Tracker:
    def __init__(self, cfg: Config, primary, fallback=None, metadata=None, clock=time.monotonic, routes=None):
        self.cfg = cfg
        self.routes = routes
        self.primary, self.fallback, self.metadata = primary, fallback, metadata
        self.clock = clock
        self.selector = Selector(cfg.tracking)
        self.status = Status()
        self._primary_failures = 0
        self._on_fallback_since: float | None = None
        self._failures = 0
        self._next_poll = 0.0
        self._md_retry: dict[str, float] = {}
        self._served_by = primary
        self._md: Metadata | None = None
        self._memo: dict[str, tuple[float, Metadata | None]] = {}
        self.state: DisplayState | None = None
        self.started = clock()
        from .selection import airline_codes

        for key, label in (("airlines", "only these airlines"), ("exclude_airlines", "hiding airlines")):
            entries = getattr(cfg.tracking, key)
            if entries:
                log.info("%s: %s", label, ", ".join(sorted(airline_codes(entries))) or "none recognised")
                bad = [e for e in entries if not airline_codes([e])]
                if bad:
                    log.warning("%s: not recognised and ignored: %s", key, ", ".join(bad))

    # -- providers ---------------------------------------------------------------------------
    def _provider_order(self, now: float) -> list:
        if self.fallback is None:
            return [self.primary]
        if self._on_fallback_since is not None and now - self._on_fallback_since < PRIMARY_RETRY_S:
            return [self.fallback]
        return [self.primary, self.fallback]

    def _fetch(self, now: float):
        loc = self.cfg.location
        nm = miles_to_nm(self.cfg.tracking.radius_miles) + 1
        last: Exception | None = None
        for p in self._provider_order(now):
            try:
                ac = p.fetch(loc.latitude, loc.longitude, nm)
            except ProviderError as e:
                last = e
                log.warning("%s failed: %s", p.name, e)
                if p is self.primary:
                    self._primary_failures += 1
                    if isinstance(e, AccessDenied):      # refused outright: no point retrying first
                        self._primary_failures = max(self._primary_failures, FAILOVER_AFTER)
                    if self._primary_failures < FAILOVER_AFTER or self.fallback is None:
                        raise
                    if self.fallback is not None and self._on_fallback_since is None:
                        log.warning("switching to fallback provider %s", self.fallback.name)
                continue
            if p is self.primary:
                if self._on_fallback_since is not None:
                    log.info("primary provider %s is back", p.name)
                self._primary_failures, self._on_fallback_since = 0, None
            elif self._on_fallback_since is None or now - self._on_fallback_since >= PRIMARY_RETRY_S:
                self._on_fallback_since = now
            self.status.provider = p.name
            self._served_by = p
            return ac
        raise last or ProviderError("no provider")

    def _lookup(self, c: Candidate, now: float) -> Metadata | None:
        hex_ = c.aircraft.hex
        md = None
        if self.metadata is not None and self._md_retry.get(hex_, 0) <= now:
            try:
                md = self.metadata.lookup(hex_, c.aircraft.callsign)
            except ProviderError as e:
                log.warning("metadata for %s failed: %s", hex_, e)
                self._md_retry[hex_] = now + METADATA_RETRY_S
        return with_second_route(md, c, self.routes)

    def _route_status(self, c: Candidate, now: float, fetch: bool) -> tuple[Metadata | None, str]:
        """(metadata, "yes" | "no" | "unknown"). Unknown = not looked up yet or the lookup failed."""
        hex_ = c.aircraft.hex
        hit = self._memo.get(hex_)
        if hit and hit[0] > now:
            md = hit[1]
        elif fetch:
            md = self._lookup(c, now)
            if self._md_retry.get(hex_, 0) > now:          # ADSBDB failed: try again later
                return md, "unknown"
            self._memo[hex_] = (now + ROUTE_MEMO_S, md)
        else:
            return None, "unknown"
        md = md or Metadata()
        shown, _ = route_verdict(c.aircraft, md.route, md.route_coords, md.route_stops)
        return md, "yes" if shown else "no"

    def _pool(self, cands: list[Candidate], now: float) -> tuple[list[Candidate], dict]:
        """Candidates the selector may pick from (D-033) and the metadata found on the way."""
        mds: dict[str, Metadata | None] = {}
        if not self.cfg.tracking.prefer_flights_with_route or not cands:
            return cands, mds
        budget, routed = ROUTE_LOOKUPS_PER_POLL, []
        for c in cands:
            known = c.aircraft.hex in self._memo and self._memo[c.aircraft.hex][0] > now
            fetch = not known and budget > 0
            budget -= fetch
            md, st = self._route_status(c, now, fetch)
            mds[c.aircraft.hex] = md
            if st == "yes":
                routed.append(c)
        if not routed:
            return cands, mds                                  # nobody has a route: closest overall
        cur = self.selector.current
        in_dwell = now - self.selector.since < self.cfg.tracking.min_dwell_seconds
        if cur and in_dwell and all(c.aircraft.hex != cur for c in routed):
            routed += [c for c in cands if c.aircraft.hex == cur]   # don't yank it before its dwell
            routed.sort(key=lambda c: (c.distance_mi, c.aircraft.hex))
        return routed, mds

    # -- main step ---------------------------------------------------------------------------
    def due(self) -> bool:
        return self.clock() >= self._next_poll

    def poll(self) -> DisplayState | None:
        """One polling cycle. Updates and returns ``self.state``."""
        now = self.clock()
        interval = self.cfg.providers.poll_interval_seconds
        try:
            aircraft = self._fetch(now)
        except RateLimited as e:
            self._failures += 1
            self.status.last_error = str(e)
            self._next_poll = now + max(e.retry_after or 0, min(MAX_BACKOFF_S, interval * 2 ** self._failures))
            return self.state
        except ProviderError as e:
            self._failures += 1
            self.status.last_error = str(e)
            self._next_poll = now + min(MAX_BACKOFF_S, interval * 2 ** (self._failures - 1))
            log.warning("no data (%s); next try in %.0f s", e, self._next_poll - now)
            if self.degraded:
                self.state = None
            return self.state
        self._failures = 0
        self._next_poll = now + max(interval, getattr(self._served_by, "min_interval_s", 0))
        self.status.last_ok, self.status.last_error = now, None
        loc = self.cfg.location
        cands = candidates(aircraft, loc.latitude, loc.longitude, self.cfg.tracking)
        self.status.seen, self.status.in_range = len(aircraft), len(cands)
        for h in [h for h, (exp, _) in self._memo.items() if exp <= now]:
            del self._memo[h]
        pool, mds = self._pool(cands, now)
        chosen = self.selector.choose(pool, now)
        prev = self.state.aircraft.hex if self.state else None
        new = chosen is not None and chosen.aircraft.hex != prev
        if chosen is None:
            self._md = None
        elif mds.get(chosen.aircraft.hex) is not None:
            self._md = mds[chosen.aircraft.hex]
        else:
            self._md = self._lookup(chosen, now)                      # clients cache, so this is cheap
        self.state = build_state(chosen, self._md) if chosen else None
        if new:
            s, md = self.state, self._md or Metadata()
            _, why = route_verdict(s.aircraft, md.route, md.route_coords, md.route_stops)
            src = f" ({md.route_source})" if md.route_source else ""
            cat = route_category(why, bool(getattr(self.routes, "capped", False)))
            in_pool = {c.aircraft.hex for c in pool}
            skipped = sum(1 for c in cands if c.distance_mi < s.distance_mi and c.aircraft.hex not in in_pool)
            log.info("showing %s (%s) %.1f mi, route %s%s [route:%s]%s", s.ident or s.aircraft.hex,
                     s.aircraft.hex, s.distance_mi, why, src, cat,
                     f" (skipped {skipped} closer without a route)" if skipped else "")
        elif not self.state and prev:
            log.info("no aircraft in range")
        return self.state

    @property
    def degraded(self) -> bool:
        last = self.status.last_ok if self.status.last_ok is not None else self.started
        return self.clock() - last >= DEGRADED_AFTER_S


def _hhmm(s: str) -> dtime:
    h, m = s.split(":")
    return dtime(int(h), int(m))


def brightness_for(cfg: Config, now: datetime) -> int:
    """Daytime brightness, or the night level between night_start and night_end (may wrap midnight)."""
    d = cfg.display
    if not d.night_dimming:
        return d.brightness
    start, end, t = _hhmm(d.night_start), _hhmm(d.night_end), now.time()
    night = (start <= t or t < end) if start > end else (start <= t < end)
    return d.night_brightness if night else d.brightness
