"""Tracker: provider fallback, back-off, degraded state, metadata merge; brightness; config; CLI."""
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from flightwall import app
from flightwall.config import Config, load_config
from flightwall.models import Aircraft, AircraftInfo, Airline, Airport, Route
from flightwall.providers import AccessDenied, ProviderError, RateLimited
from flightwall.providers.metadata.adsbdb import Metadata
from flightwall.render import render_frame
from flightwall.selection import Candidate

EXAMPLE = str(Path(__file__).parents[1] / "config" / "flightwall.example.toml")   # never the local config

HOME = (41.7508, -88.1535)
ORD, LAX = (41.9786, -87.9048), (33.9425, -118.4081)
UAL = Aircraft("a1b2c3", HOME[0] + 0.01, HOME[1], callsign="UAL1544", altitude_ft=9000, vertical_rate_fpm=1500,
               description="BOEING 737 MAX 8", operator="UNITED AIRLINES INC")


class FakeProvider:
    def __init__(self, name, results, min_interval_s=0):
        self.name, self.results, self.calls, self.min_interval_s = name, list(results), 0, min_interval_s

    def fetch(self, lat, lon, nm):
        self.calls += 1
        r = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(r, Exception):
            raise r
        return r


class FakeMetadata:
    def __init__(self, md=None, error=None):
        self.md, self.error, self.calls = md, error, 0

    def lookup(self, hex_, callsign):
        self.calls += 1
        if self.error:
            raise self.error
        return self.md


class FakeRoutes:
    daily_cap = 150
    capped = False

    def __init__(self, result=(None, (None, None), ()), error=None):
        self.result, self.error, self.calls = result, error, 0

    def lookup(self, callsign):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def tracker(primary, fallback=None, md=None):
    clock = Clock()
    return app.Tracker(Config(), primary, fallback, md, clock=clock), clock


def test_build_state_uses_metadata_and_checks_route():
    md = Metadata(AircraftInfo("Boeing", "737 MAX 8", "N37502", "United Airlines"),
                  Airline("UAL", "UA", "United Airlines"),
                  Route(Airport("ORD", "KORD", "Chicago"), Airport("LAX", "KLAX", "Los Angeles")), (ORD, LAX))
    s = app.build_state(Candidate(UAL, 0.7, 10), md)
    assert s.ident == "UA1544" and s.route.destination.iata == "LAX" and s.info.manufacturer == "Boeing"
    wrong = replace(md, route_coords=(LAX, (47.45, -122.31)))
    assert app.build_state(Candidate(UAL, 0.7, 10), wrong).route is None


def test_build_state_without_metadata_uses_provider_text_only():
    s = app.build_state(Candidate(UAL, 0.7, 10), None)
    assert s.airline.name == "United Airlines" and s.airline.iata == "UA"     # from the logo index
    assert s.info.model == "Boeing 737 Max 8" and s.info.owner == "United Airlines Inc"
    assert s.route is None
    bare = app.build_state(Candidate(Aircraft("abc123", *HOME, callsign="ZZZ123"), 1, 0), None)
    assert bare.airline is None and bare.info == AircraftInfo() and bare.route is None


def test_poll_shows_closest_commercial():
    p = FakeProvider("p", [[UAL, Aircraft("ga", *HOME, callsign="N1", altitude_ft=2000)]])
    t, _ = tracker(p, md=FakeMetadata(Metadata()))
    s = t.poll()
    assert s.aircraft.hex == "a1b2c3" and t.status.in_range == 1 and t.status.seen == 2
    assert not t.due()


def test_failover_after_three_failures_and_back():
    p = FakeProvider("p", [ProviderError("down")])
    f = FakeProvider("f", [[UAL]])
    t, clock = tracker(p, f)
    for _ in range(2):
        assert t.poll() is None
        clock.t = t._next_poll
    assert f.calls == 0
    assert t.poll().aircraft.hex == "a1b2c3" and t.status.provider == "f"
    clock.t = t._next_poll
    t.poll()
    assert p.calls == 3 and f.calls == 2                 # stays on fallback, primary not hammered
    p.results = [[UAL]]
    clock.t += app.PRIMARY_RETRY_S
    t.poll()
    assert t.status.provider == "p" and t._primary_failures == 0


def test_access_denied_fails_over_at_once_and_fallback_quota_is_respected():
    p = FakeProvider("airplanes_live", [AccessDenied("403")])
    f = FakeProvider("adsb_lol", [[UAL]], min_interval_s=180)
    t, clock = tracker(p, f)
    assert t.poll().aircraft.hex == "a1b2c3" and t.status.provider == "adsb_lol"
    assert t._next_poll - clock.t == 180


def test_access_denied_without_fallback_backs_off():
    t, clock = tracker(FakeProvider("p", [AccessDenied("403")]))
    assert t.poll() is None and t._next_poll - clock.t == 5


def test_cli_list_falls_back(monkeypatch, capsys):
    from flightwall import __main__ as cli

    provs = {"adsb_fi": FakeProvider("adsb_fi", [AccessDenied("adsb_fi: access refused (HTTP 403)")]),
             "adsb_lol": FakeProvider("adsb_lol", [[UAL]])}
    monkeypatch.setattr(cli, "make_provider", lambda name, timeout: provs[name])
    assert cli.main(["--config", EXAMPLE, "list", "--no-metadata"]) == 0
    out = capsys.readouterr().out
    assert "access refused" in out and "adsb_lol: 1 aircraft" in out


def test_backoff_and_degraded():
    p = FakeProvider("p", [[UAL], ProviderError("x")])
    t, clock = tracker(p)
    t.poll()
    assert t.state is not None and not t.degraded
    gaps = []
    for _ in range(5):
        clock.t = t._next_poll
        before = clock.t
        t.poll()
        gaps.append(t._next_poll - before)
    assert gaps == [5, 10, 20, 40, 60]
    assert t.degraded and t.state is None


def test_rate_limit_respects_retry_after():
    t, clock = tracker(FakeProvider("p", [RateLimited(90)]))
    t.poll()
    assert t._next_poll - clock.t == 90


def test_metadata_error_is_not_fatal_and_not_retried_at_once():
    md = FakeMetadata(error=ProviderError("adsbdb down"))
    t, clock = tracker(FakeProvider("p", [[UAL]]), md=md)
    assert t.poll().airline.name == "United Airlines"
    clock.t = t._next_poll
    t.poll()
    assert md.calls == 1


@pytest.mark.parametrize("hhmm,expected", [("12:00", 60), ("22:30", 15), ("02:00", 15), ("06:30", 60), ("21:59", 60)])
def test_night_brightness(hhmm, expected):
    h, m = map(int, hhmm.split(":"))
    assert app.brightness_for(Config(), datetime(2026, 12, 11, h, m)) == expected


def test_brightness_without_dimming():
    cfg = Config(display=replace(Config().display, night_dimming=False))
    assert app.brightness_for(cfg, datetime(2026, 12, 11, 23, 0)) == 60


def test_config_example_and_local(tmp_path):
    ex = load_config(Path(__file__).parents[1] / "config" / "flightwall.example.toml")
    assert ex.is_placeholder_location and ex.tracking.commercial_only and ex.tracking.radius_miles == 15
    assert ex.providers.position == "adsb_fi" and ex.providers.position_fallback == "adsb_lol" and "EJA" in ex.tracking.exclude_operators
    local = tmp_path / "flightwall.toml"
    local.write_text('[location]\nlatitude = 41.70\nlongitude = -88.20\n[tracking]\ncategories = ["a3"]\n'
                     'airlines = ["ua", " SKW ", ""]\n')
    cfg = load_config(local)
    assert not cfg.is_placeholder_location and cfg.tracking.categories == ("A3",)
    assert cfg.tracking.airlines == ("UA", "SKW")
    assert ex.tracking.airlines == () and ex.providers.poll_interval_seconds == 5 and ex.tracking.min_dwell_seconds == 10
    bad = tmp_path / "bad.toml"
    bad.write_text("[location]\nlatitude = 141\nlongitude = 0\n")
    with pytest.raises(ValueError):
        load_config(bad)


def test_degraded_idle_frame_renders():
    img = render_frame(None, now=datetime(2026, 12, 11, 9, 5), message="NO DATA - CHECKING CONNECTION")
    assert img.size == (192, 64)


def test_cli_list(monkeypatch, capsys, tmp_path):
    from flightwall import __main__ as cli

    fake = FakeProvider("airplanes_live", [[UAL, Aircraft("ga", *HOME, callsign="N1", altitude_ft=2000)]])
    monkeypatch.setattr(cli, "make_provider", lambda name, timeout: fake)
    png = tmp_path / "f.png"
    assert cli.main(["--config", EXAMPLE, "list", "--no-metadata", "--png", str(png)]) == 0
    out = capsys.readouterr().out
    assert "PLACEHOLDER" in out and "UA1544" in out and "1 pass the filters" in out and png.exists()


def test_cli_run_once_png(monkeypatch, tmp_path):
    from flightwall import __main__ as cli

    monkeypatch.setattr(cli, "make_provider", lambda name, timeout: FakeProvider(name, [[UAL]]))
    monkeypatch.setattr(cli, "AdsbdbClient", lambda timeout: FakeMetadata(Metadata()))
    monkeypatch.setattr(cli, "AdsblolRouteClient", lambda timeout: FakeRoutes())
    png = tmp_path / "live.png"
    assert cli.main(["--config", EXAMPLE, "run", "--once", "--png", str(png)]) == 0
    assert png.exists()


@pytest.mark.parametrize("text,ok", [("41.75081, -88.15349", True), ("41.75081 -88.15349", True),
                                     ("41.7,-88.1", True), ("-88.15, 41.75", False), ("41.7", False), ("abc, def", False)])
def test_parse_coords(text, ok):
    from flightwall.__main__ import parse_coords

    if ok:
        assert parse_coords(text)[0] > 41
    else:
        with pytest.raises(ValueError):
            parse_coords(text)


def test_set_home_creates_and_updates_local_config(tmp_path, capsys):
    from flightwall import __main__ as cli

    path = tmp_path / "flightwall.toml"
    assert cli.main(["--config", str(path), "set-home", "41.70001,", "-88.20002"]) == 0
    cfg = load_config(path)
    assert (cfg.location.latitude, cfg.location.longitude) == (41.70001, -88.20002)
    assert cfg.tracking.commercial_only and cfg.matrix.port_panels == (2, 1, 3)    # rest copied from example
    assert cli.main(["--config", str(path), "set-home", "41.8, -88.1"]) == 0
    assert load_config(path).location.latitude == 41.8
    assert "never uploaded" in capsys.readouterr().out
    assert cli.main(["--config", str(path), "set-home", "nonsense"]) == 2


def test_second_route_source_fills_gap_only():
    c = Candidate(UAL, 0.7, 10)
    lol = FakeRoutes((Route(Airport("ORD", "KORD", "Chicago"), Airport("LAX", "KLAX", "Los Angeles")), (ORD, LAX), ()))
    md = app.with_second_route(Metadata(), c, lol)
    assert md.route_source == "adsb.lol" and app.build_state(c, md).route.destination.iata == "LAX"
    full = Metadata(route=Route(Airport("ORD"), Airport("DEN")), route_coords=(ORD, (39.86, -104.67)), route_source="adsbdb")
    assert app.with_second_route(full, c, lol) is full and lol.calls == 1
    assert app.with_second_route(None, c, FakeRoutes(error=ProviderError("x"))).route is None
    assert app.with_second_route(None, c, None) == Metadata()


def test_tracker_uses_second_route_source():
    lol = FakeRoutes((Route(Airport("ORD"), Airport("LAX")), (ORD, LAX), ()))
    clock = Clock()
    t = app.Tracker(Config(), FakeProvider("p", [[UAL]]), None, FakeMetadata(Metadata()), clock=clock, routes=lol)
    assert t.poll().route.destination.iata == "LAX"


def test_cli_list_shows_route_reasons(monkeypatch, capsys):
    from flightwall import __main__ as cli

    monkeypatch.setattr(cli, "make_provider", lambda name, timeout: FakeProvider(name, [[UAL]]))
    monkeypatch.setattr(cli, "AdsbdbClient", lambda timeout: FakeMetadata(Metadata()))
    monkeypatch.setattr(cli, "AdsblolRouteClient", lambda timeout: FakeRoutes())
    assert cli.main(["--config", EXAMPLE, "list"]) == 0
    assert "no route in the databases" in capsys.readouterr().out


def test_multi_leg_route_picks_leg_in_state():
    phx, msn = (33.4343, -112.0116), (43.1399, -89.3375)
    stops = ((Airport("PHX"), phx), (Airport("ORD"), ORD), (Airport("MSN"), msn))
    md = Metadata(route=Route(Airport("PHX"), Airport("MSN")), route_coords=(phx, msn), route_stops=stops)
    down = replace(UAL, vertical_rate_fpm=-1200, track_deg=40)
    s = app.build_state(Candidate(down, 4, 200), md)
    assert (s.route.origin.iata, s.route.destination.iata) == ("PHX", "ORD")


class RouteMetadata:
    """ADSBDB fake: routes by callsign; counts lookups."""

    def __init__(self, routes, fail=()):
        self.routes, self.fail, self.calls = routes, set(fail), []

    def lookup(self, hex_, callsign):
        self.calls.append(hex_)
        if hex_ in self.fail:
            raise ProviderError("down")
        r = self.routes.get(callsign)
        return Metadata(route=r[0], route_coords=r[1], route_source="adsbdb") if r else Metadata()


def _plane(hex_, miles_south, cs):
    return Aircraft(hex_, HOME[0] - miles_south / 69.05, HOME[1], callsign=cs, altitude_ft=9000)


ORD_LAX = (Route(Airport("ORD"), Airport("LAX")), (ORD, LAX))


def test_prefers_closest_flight_with_route():
    near, far = _plane("near", 1, "SKW1"), _plane("far", 6, "UAL2")
    md = RouteMetadata({"UAL2": ORD_LAX})
    t, clock = tracker(FakeProvider("p", [[near, far]]), md=md)
    s = t.poll()
    assert s.aircraft.hex == "far" and s.route.destination.iata == "LAX"


def test_no_route_anywhere_shows_closest():
    t, _ = tracker(FakeProvider("p", [[_plane("near", 1, "SKW1"), _plane("far", 6, "UAL2")]]), md=RouteMetadata({}))
    s = t.poll()
    assert s.aircraft.hex == "near" and s.route is None


def test_preference_can_be_turned_off():
    cfg = Config(tracking=replace(Config().tracking, prefer_flights_with_route=False))
    md = RouteMetadata({"UAL2": ORD_LAX})
    t = app.Tracker(cfg, FakeProvider("p", [[_plane("near", 1, "SKW1"), _plane("far", 6, "UAL2")]]), None, md, clock=Clock())
    assert t.poll().aircraft.hex == "near"


def test_lookup_budget_and_pending_is_not_no_route():
    planes = [_plane(f"p{i}", i + 1, f"SKW{i}") for i in range(5)] + [_plane("ual", 8, "UAL2")]
    md = RouteMetadata({"UAL2": ORD_LAX})
    t, clock = tracker(FakeProvider("p", [planes]), md=md)
    assert t.poll().aircraft.hex == "p0"                   # only 3 looked up so far, none routed
    assert len(md.calls) == 3
    clock.t = t._next_poll
    assert t.poll().aircraft.hex == "p0" and len(md.calls) == 6   # ual found, but p0's 10 s not up
    clock.t = t._next_poll
    assert t.poll().aircraft.hex == "ual"                  # dwell over: closest routed flight wins
    assert len(md.calls) == 6                              # each aircraft looked up once (memo)


def test_failed_lookup_is_retried_not_treated_as_no_route():
    near = _plane("near", 1, "UAL9")
    md = RouteMetadata({"UAL9": ORD_LAX}, fail={"near"})
    t, clock = tracker(FakeProvider("p", [[near]]), md=md)
    t.poll()
    md.fail.clear()
    clock.t += app.METADATA_RETRY_S + 1
    assert t.poll().route is not None


def test_closer_routed_flight_takes_over_within_15s():
    a, b = _plane("a", 6, "UAL1"), _plane("b", 2, "UAL2")
    md = RouteMetadata({"UAL1": ORD_LAX, "UAL2": ORD_LAX})
    prov = FakeProvider("p", [[a]])
    t, clock = tracker(prov, md=md)
    t.poll()
    start = clock.t
    prov.results = [[a, b]]
    while t.state.aircraft.hex != "b":
        clock.t = t._next_poll
        t.poll()
    assert clock.t - start <= 15


@pytest.mark.parametrize("why,capped,cat", [
    ("shown", False, "shown"), ("shown leg PHX->ORD of PHX-ORD-MSN (x)", False, "shown"),
    ("no route in the databases", False, "no-route"), ("no route in the databases", True, "no-route-cap"),
    ("hidden: off the route (80 mi detour)", False, "hidden-detour"),
    ("hidden: flying back toward the origin (route reversed?)", False, "hidden-direction"),
    ("hidden: multi-leg PHX-ORD-MSN, can't tell which leg", False, "hidden-multileg"),
    ("route incomplete", False, "incomplete"), ("hidden: no airport coordinates", False, "hidden-coords"),
])
def test_route_category(why, capped, cat):
    assert app.route_category(why, capped) == cat
