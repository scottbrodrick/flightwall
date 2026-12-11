"""Parsing and HTTP behavior of the position and metadata providers (synthetic fixtures, no network)."""
import json
from pathlib import Path

import pytest

from flightwall.providers import ProviderError, RateLimited
from flightwall.providers.metadata.adsbdb import AdsbdbClient, parse
from flightwall.providers.positions import make_provider
from flightwall.providers.positions.readsb import ReadsbPointProvider, parse_aircraft, parse_response

FIX = Path(__file__).parent / "fixtures" / "providers"


def load(name):
    return json.loads((FIX / name).read_text())


class FakeResponse:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code, self._data, self.headers = status, data, headers or {}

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
    s = FakeSession(FakeResponse(data={"ac": []}), FakeResponse(data={"ac": []}))
    p = ReadsbPointProvider("airplanes_live", "https://api.airplanes.live/v2/", timeout=3, session=s)
    p.fetch(41.75081, -88.15349, 5.3)
    p.fetch(41.7, -88.1, 900)
    assert s.calls[0] == ("https://api.airplanes.live/v2/point/41.7508/-88.1535/6", None, 3)
    assert s.calls[1][0].endswith("/250")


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


def test_make_provider():
    assert make_provider("adsb_lol").base_url == "https://api.adsb.lol/v2"
    with pytest.raises(ValueError):
        make_provider("flightradar")


def test_parse_adsbdb_fixture():
    md = parse(load("adsbdb_ual1544.json"))
    assert md.info.manufacturer == "Boeing" and md.info.model == "737 MAX 8" and md.info.registration == "N37502"
    assert md.airline.name == "United Airlines" and md.airline.iata == "UA"
    assert md.route.origin.iata == "ORD" and md.route.destination.city == "Los Angeles"
    assert md.route_coords[0] == (41.9786, -87.9048)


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
