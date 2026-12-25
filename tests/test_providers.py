"""Parsing and HTTP behavior of the position and metadata providers (synthetic fixtures, no network)."""
import json
from pathlib import Path

import pytest

from flightwall.providers import AccessDenied, ProviderError, RateLimited
from flightwall.providers.metadata.adsbdb import AdsbdbClient, parse
from flightwall.providers.positions import make_provider
from flightwall.providers.positions.readsb import (ADSB_FI, ADSB_LOL, ReadsbPointProvider, parse_aircraft,
                                                   parse_response)

FIX = Path(__file__).parent / "fixtures" / "providers"


def load(name):
    return json.loads((FIX / name).read_text())


class FakeResponse:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code, self._data, self.headers = status, data, headers or {}
        self.content = b"" if data is None else b"x"

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params, timeout))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_parse_readsb_fixture():
    ac = {a.hex: a for a in parse_response(load("readsb_point.json"))}
    assert set(ac) == {"a1b2c3", "abcdef", "ae1234", "a9f001", "a44444", "a55555", "2a0001"}  # no-position one dropped
    u = ac["a1b2c3"]
    assert u.callsign == "UAL1544" and u.registration == "N37502" and u.type_code == "B38M"
    assert u.altitude_ft == 9025 and u.vertical_rate_fpm == 1856 and u.ground_speed_kt == 287.4
    assert u.description == "BOEING 737 MAX 8" and u.operator == "UNITED AIRLINES INC"
    assert not u.on_ground and not u.military and u.category == "A3"
    assert ac["a9f001"].on_ground and ac["a9f001"].altitude_ft is None
    assert ac["ae1234"].military and ac["ae1234"].vertical_rate_fpm == -64   # geom_rate fallback
    assert ac["2a0001"].callsign is None


@pytest.mark.parametrize("rec", [
    {"hex": "a1", "lat": "x", "lon": 1}, {"hex": "a1", "lat": 95, "lon": 1}, {"lat": 1, "lon": 1},
    {"hex": "a1", "lat": float("nan"), "lon": 1}, {"hex": "a1", "lat": True, "lon": 1},
])
def test_parse_rejects_bad_positions(rec):
    assert parse_aircraft(rec) is None


def test_parse_tolerates_odd_fields():
    a = parse_aircraft({"hex": "A1B2C3", "lat": 41, "lon": -88, "alt_baro": "weird", "gs": "fast",
                        "flight": "   ", "dbFlags": "1"})
    assert a.hex == "a1b2c3" and a.altitude_ft is None and a.ground_speed_kt is None
    assert a.callsign is None and not a.military


def test_parse_response_shape_errors():
    with pytest.raises(ProviderError):
        parse_response(["not", "a", "dict"])
    assert parse_response({"ac": None, "msg": "No error"}) == []


def test_provider_url_and_radius_clamp():
    s = FakeSession(FakeResponse(data={"ac": []}), FakeResponse(data={"ac": []}), FakeResponse(data={"ac": []}))
    p = ReadsbPointProvider("adsb_fi", ADSB_FI, timeout=3, session=s)
    p.fetch(41.75081, -88.15349, 5.3)
    p.fetch(41.7, -88.1, 900)
    assert s.calls[0] == ("https://opendata.adsb.fi/api/v3/lat/41.7508/lon/-88.1535/dist/6", None, 3)
    assert s.calls[1][0].endswith("/dist/250")
    ReadsbPointProvider("adsb_lol", ADSB_LOL, session=s).fetch(41.7, -88.1, 5)
    assert s.calls[2][0] == "https://api.adsb.lol/v2/point/41.7000/-88.1000/5"


def test_aircraft_key_variant():
    assert len(parse_response({"aircraft": [{"hex": "a1", "lat": 41, "lon": -88}]})) == 1


def test_access_denied():
    p = ReadsbPointProvider("airplanes_live", ADSB_FI, session=FakeSession(FakeResponse(403)))
    with pytest.raises(AccessDenied):
        p.fetch(41, -88, 5)


def test_provider_errors():
    import requests

    p = ReadsbPointProvider("x", "https://h/v2", session=FakeSession(
        FakeResponse(429, headers={"Retry-After": "7"}), FakeResponse(503), FakeResponse(data=ValueError()),
        requests.Timeout()))
    with pytest.raises(RateLimited) as e:
        p.fetch(41, -88, 5)
    assert e.value.retry_after == 7
    for _ in range(3):
        with pytest.raises(ProviderError):
            p.fetch(41, -88, 5)


def test_make_provider(monkeypatch):
    monkeypatch.delenv("ADSBLOL_API_KEY", raising=False)
    lol = make_provider("adsb_lol")
    assert lol.url_template == ADSB_LOL and lol.min_interval_s == 180 and lol.api_key is None
    assert make_provider("adsb_fi").min_interval_s == 0
    monkeypatch.setenv("ADSBLOL_API_KEY", "k123")
    lol = make_provider("adsb_lol")
    assert lol.min_interval_s == 150 and lol.session.headers["x-api-key"] == "k123"
    with pytest.raises(ValueError):
        make_provider("flightradar")


def test_parse_adsbdb_fixture():
    md = parse(load("adsbdb_ual1544.json"))
    assert md.info.manufacturer == "Boeing" and md.info.model == "737 MAX 8" and md.info.registration == "N37502"
    assert md.airline.name == "United Airlines" and md.airline.iata == "UA"
    assert md.route.origin.iata == "ORD" and md.route.destination.city == "Los Angeles"
    assert md.route_coords[0] == (41.9786, -87.9048)


def test_parse_adsbdb_midpoint():
    data = load("adsbdb_ual1544.json")
    data["response"]["flightroute"]["midpoint"] = {"iata_code": "DEN", "icao_code": "KDEN", "municipality": "Denver",
                                                   "latitude": 39.86, "longitude": -104.67}
    md = parse(data)
    assert [a.iata for a, _ in md.route_stops] == ["ORD", "DEN", "LAX"]
    assert parse(load("adsbdb_ual1544.json")).route_stops == ()


def test_parse_adsbdb_unknown_shapes():
    assert parse({"response": "unknown aircraft"}).info is None
    assert parse(None).route is None


def test_adsbdb_cache_and_ttl():
    t = [0.0]
    s = FakeSession(FakeResponse(data=load("adsbdb_ual1544.json")), FakeResponse(data=load("adsbdb_ual1544.json")))
    c = AdsbdbClient(session=s, clock=lambda: t[0])
    assert c.lookup("A1B2C3", "UAL1544 ").route is not None
    assert c.lookup("a1b2c3", "UAL1544").route is not None
    assert len(s.calls) == 1 and s.calls[0][1] == {"callsign": "UAL1544"}
    t[0] = 86401
    c.lookup("a1b2c3", "UAL1544")
    assert len(s.calls) == 2


def test_adsbdb_404_falls_back_to_callsign_route():
    route_only = {"response": {"flightroute": load("adsbdb_ual1544.json")["response"]["flightroute"]}}
    s = FakeSession(FakeResponse(404), FakeResponse(data=route_only))
    md = AdsbdbClient(session=s).lookup("a00001", "UAL1544")
    assert md.info is None and md.route.destination.iata == "LAX"
    assert s.calls[1][0].endswith("/callsign/UAL1544")


def test_adsbdb_miss_is_cached():
    s = FakeSession(FakeResponse(404))
    c = AdsbdbClient(session=s)
    assert c.lookup("a00002", None).info is None
    assert c.lookup("a00002", None).info is None
    assert len(s.calls) == 1


def test_adsbdb_errors_raise():
    with pytest.raises(RateLimited):
        AdsbdbClient(session=FakeSession(FakeResponse(429))).lookup("a1", "X")
    with pytest.raises(ProviderError):
        AdsbdbClient(session=FakeSession(FakeResponse(500))).lookup("a1", "X")


LOL_ROUTE = {"callsign": "SKW5432", "airport_codes": "KORD-KMSN", "plausible": True, "_airports": [
    {"iata": "ORD", "icao": "KORD", "location": "Chicago", "lat": 41.9786, "lon": -87.9048},
    {"iata": "MSN", "icao": "KMSN", "location": "Madison", "lat": 43.1399, "lon": -89.3375}]}


def test_adsblol_route_parse():
    from flightwall.providers.metadata.adsblol_routes import parse

    route, coords, stops = parse(LOL_ROUTE)
    assert route.origin.iata == "ORD" and route.destination.city == "Madison" and coords[1] == (43.1399, -89.3375)
    assert len(stops) == 2
    three = dict(LOL_ROUTE, _airports=[{"iata": "PHX", "lat": 33.43, "lon": -112.01}] + LOL_ROUTE["_airports"])
    route, _, stops = parse(three)
    assert (route.origin.iata, route.destination.iata) == ("PHX", "MSN") and [a.iata for a, _ in stops] == ["PHX", "ORD", "MSN"]
    assert parse([LOL_ROUTE])[0].destination.iata == "MSN"
    assert parse(dict(LOL_ROUTE, plausible=False))[0] is None
    assert parse({"_airports": [LOL_ROUTE["_airports"][0]]})[0] is None
    assert parse(None)[0] is None and parse([])[0] is None


def test_adsblol_route_client_cache_cap_and_errors():
    from flightwall.providers.metadata.adsblol_routes import AdsblolRouteClient

    s = FakeSession(FakeResponse(data=LOL_ROUTE), FakeResponse(404), FakeResponse(201))
    c = AdsblolRouteClient(session=s, daily_cap=3)
    assert c.lookup("skw5432 ")[0].destination.iata == "MSN"
    assert c.lookup("SKW5432")[0] is not None and len(s.calls) == 1
    assert s.calls[0][0] == "https://api.adsb.lol/api/0/route/SKW5432"
    assert c.lookup("AAL1")[0] is None and c.lookup("AAL1")[0] is None and len(s.calls) == 2
    assert c.lookup("DAL2")[0] is None and len(s.calls) == 3       # empty 201
    assert c.lookup("UAL3")[0] is None and len(s.calls) == 3       # daily cap reached: no request
    assert c.lookup(None)[0] is None
    with pytest.raises(RateLimited):
        AdsblolRouteClient(session=FakeSession(FakeResponse(429))).lookup("X1")


def test_adsblol_route_cap_flag(monkeypatch):
    from flightwall.providers.metadata.adsblol_routes import AdsblolRouteClient

    monkeypatch.delenv("ADSBLOL_API_KEY", raising=False)
    assert AdsblolRouteClient(session=FakeSession()).daily_cap == 150
    monkeypatch.setenv("ADSBLOL_API_KEY", "k")
    assert AdsblolRouteClient(session=FakeSession()).daily_cap == 400
    c = AdsblolRouteClient(session=FakeSession(FakeResponse(404)), daily_cap=1)
    assert not c.capped
    c.lookup("AAL1")
    assert c.capped
