"""Filters, closest-first ordering, hysteresis/dwell and the D-010 route check."""
from dataclasses import replace

import pytest

from flightwall.config import TrackingConfig
from flightwall.models import Aircraft, Airport, Route
from flightwall.selection import (Selector, candidates, checked_route, is_commercial, route_is_plausible,
                                  route_verdict, choose_leg)

HOME = (41.7508, -88.1535)
MI_LAT = 1 / 69.05     # degrees latitude per statute mile


def ac(hex_, miles_north, callsign="UAL1", **kw):
    kw.setdefault("altitude_ft", 8000)
    return Aircraft(hex=hex_, lat=HOME[0] + miles_north * MI_LAT, lon=HOME[1], callsign=callsign, **kw)


T = TrackingConfig()


@pytest.mark.parametrize("cs,ok", [
    ("UAL1544", True), ("SKW5432", True), ("FDX12", True), ("DAL1234A", True), ("AAL100", True),
    ("N172SP", False), ("N12345", False), ("CGABC", False), ("REACH342", False), (None, False),
    ("EJA412", False), ("LXJ300", False), ("UAL", False), ("CAP2134", False),
])
def test_is_commercial_callsigns(cs, ok):
    assert is_commercial(Aircraft("a", 0, 0, callsign=cs), T.exclude_operators) is ok


def test_is_commercial_excludes_military_and_helicopters():
    assert not is_commercial(Aircraft("a", 0, 0, callsign="RCH342", military=True))
    assert not is_commercial(Aircraft("a", 0, 0, callsign="AAL7", category="A7"))


def test_filters_default():
    fleet = [
        ac("near", 1), ac("far", 6), ac("ga", 0.5, callsign="N172SP"),
        ac("ground", 0.2, on_ground=True, altitude_ft=None), ac("stale", 0.3, seen_pos_s=31),
        ac("high", 2, altitude_ft=46000), ac("mil", 0.4, callsign="RCH1", military=True),
        ac("unknown_alt", 3, altitude_ft=None),
    ]
    got = [c.aircraft.hex for c in candidates(fleet, *HOME, replace(T, radius_miles=5))]
    assert got == ["near", "unknown_alt"]
    assert "far" in [c.aircraft.hex for c in candidates(fleet, *HOME, T)]     # default 15 mi (D-029)


def test_filters_all_traffic_when_commercial_off():
    fleet = [ac("ga", 0.5, callsign="N172SP"), ac("ground", 0.2, on_ground=True), ac("cat", 1, category="A1")]
    t = replace(T, commercial_only=False, include_ground=True)
    assert [c.aircraft.hex for c in candidates(fleet, *HOME, t)] == ["ground", "ga", "cat"]
    t = replace(t, categories=("A3",))
    assert [c.aircraft.hex for c in candidates(fleet, *HOME, t)] == []


def test_distance_and_bearing():
    c = candidates([ac("n", 2)], *HOME, T)[0]
    assert c.distance_mi == pytest.approx(2, abs=0.01) and c.bearing_deg == pytest.approx(0, abs=0.5)


def test_selector_dwell_and_hysteresis():
    s = Selector(T)
    a, b = ac("a", 2), ac("b", 1.8)
    pick = lambda fleet, t: s.choose(candidates(fleet, *HOME, T), t).aircraft.hex
    assert pick([a], 0) == "a"
    assert pick([a, b], 30) == "a"                    # b only 0.2 mi closer: stays
    b2 = ac("b", 1.0)
    assert pick([a, b2], 5) == "a"                    # 1 mi closer but dwell (10 s) not done
    assert pick([a, b2], 12) == "b"                   # dwell done and > 0.5 mi closer
    assert pick([a], 26) == "a"                       # b vanished: switch at once
    assert s.switches == 2
    assert s.choose([], 27) is None and s.current is None


ORD = (41.9786, -87.9048)
LAX = (33.9425, -118.4081)
LGA = (40.7769, -73.8740)


def test_route_plausibility():
    over_naperville = Aircraft("a", *HOME)
    assert route_is_plausible(over_naperville, ORD, LAX)      # departing ORD westbound
    assert not route_is_plausible(over_naperville, LAX, (47.45, -122.31))   # LAX-SEA: wrong route
    assert route_is_plausible(over_naperville, LGA, ORD)      # arriving ORD from the east
    assert not route_is_plausible(over_naperville, None, ORD)


def test_checked_route():
    r = Route(Airport(iata="ORD"), Airport(iata="LAX"))
    a = Aircraft("a", *HOME)
    assert checked_route(a, r, (ORD, LAX)) is r
    assert checked_route(a, r, (None, LAX)) is None
    assert checked_route(a, Route(Airport(iata="ORD"), None), (ORD, None)) is None
    assert checked_route(a, None, (None, None)) is None


AUS = (30.1945, -97.6699)


def test_route_direction_check():
    sw_of_home = (HOME[0] - 0.04, HOME[1] - 0.05)          # about 4 mi SW, ~20 mi from ORD
    inbound = Aircraft("a", *sw_of_home, track_deg=54)     # flying NE toward ORD
    assert not route_is_plausible(inbound, ORD, AUS)       # database says ORD->AUS: reversed, hide
    assert route_is_plausible(inbound, AUS, ORD)           # AUS->ORD fits
    outbound = Aircraft("a", *sw_of_home, track_deg=225)
    assert route_is_plausible(outbound, ORD, AUS)
    no_track = Aircraft("a", *sw_of_home)
    assert route_is_plausible(no_track, ORD, AUS)          # cannot tell direction: distance check only
    near_ord = Aircraft("a", ORD[0] - 0.05, ORD[1] - 0.05, track_deg=45)   # departure turning near origin
    assert route_is_plausible(near_ord, ORD, AUS)


def test_vectored_traffic_keeps_route():
    sw_of_home = (HOME[0] - 0.04, HOME[1] - 0.05)
    # Arrival AUS->ORD on a westbound downwind, or a departure ORD->AUS heading east before turning:
    assert route_is_plausible(Aircraft("a", *sw_of_home, track_deg=270), AUS, ORD)
    assert route_is_plausible(Aircraft("a", *sw_of_home, track_deg=90), ORD, AUS)
    assert route_is_plausible(Aircraft("a", *sw_of_home, track_deg=4), ORD, AUS)    # 36 deg off ORD: kept


def test_route_verdict_reasons():
    a = Aircraft("a", *HOME)
    assert route_verdict(a, None, (None, None))[1] == "no route in the databases"
    assert route_verdict(a, Route(Airport("ORD"), None), (ORD, None))[1] == "route incomplete"
    assert route_verdict(a, Route(Airport("ORD"), Airport("LAX")), (None, LAX))[1] == "hidden: no airport coordinates"
    assert route_verdict(a, Route(Airport("LAX"), Airport("SEA")), (LAX, (47.45, -122.31)))[1].startswith("hidden: off the route")
    assert route_verdict(a, Route(Airport("ORD"), Airport("LAX")), (ORD, LAX))[1] == "shown"


PHX, MSN = (33.4343, -112.0116), (43.1399, -89.3375)
STOPS = ((Airport("PHX"), PHX), (Airport("ORD"), ORD), (Airport("MSN"), MSN))
NEAR = (HOME[0] - 0.04, HOME[1] - 0.05)      # ~20 mi SW of O'Hare


@pytest.mark.parametrize("kw,expected", [
    (dict(altitude_ft=10000, vertical_rate_fpm=-1200, track_deg=40), ("PHX", "ORD")),     # arriving ORD
    (dict(altitude_ft=10000, vertical_rate_fpm=2000, track_deg=330), ("ORD", "MSN")),     # departing ORD
    (dict(altitude_ft=10000, vertical_rate_fpm=0, track_deg=45), ("PHX", "ORD")),         # level, heading at ORD
    (dict(altitude_ft=10000, vertical_rate_fpm=0, track_deg=220), ("ORD", "MSN")),        # level, heading away
])
def test_multi_leg_picks_the_right_leg(kw, expected):
    route, why = route_verdict(Aircraft("a", *NEAR, **kw), None, (None, None), STOPS)
    assert (route.origin.iata, route.destination.iata) == expected and "of PHX-ORD-MSN" in why


def test_multi_leg_hides_when_unsure():
    a = Aircraft("a", *NEAR, altitude_ft=10000)                       # no climb rate, no track
    route, why = route_verdict(a, None, (None, None), STOPS)
    assert route is None and "can't tell which leg" in why
    sideways = Aircraft("a", *NEAR, vertical_rate_fpm=0, track_deg=130)   # ~90 deg off ORD
    assert route_verdict(sideways, None, (None, None), STOPS)[0] is None


def test_multi_leg_only_one_leg_fits():
    over_az = Aircraft("a", 35.0, -108.0, track_deg=60)               # between PHX and ORD, far from MSN leg
    assert choose_leg(over_az, list(STOPS)) == (0, "only leg that fits")
    lost = Aircraft("a", 25.0, -80.0)
    assert choose_leg(lost, list(STOPS))[0] is None


def test_closer_flight_takes_over_within_15_seconds():
    """D-032: with default poll (5 s) and dwell (10 s) a clearly closer flight shows by the 3rd poll."""
    from flightwall.config import ProvidersConfig

    poll = ProvidersConfig().poll_interval_seconds
    s = Selector(T)
    far, near = ac("far", 8), ac("near", 3)
    s.choose(candidates([far], *HOME, T), 0)
    t = 0.0
    while s.choose(candidates([far, near], *HOME, T), t).aircraft.hex != "near":
        t += poll
    assert t <= 15


@pytest.mark.parametrize("entries,shown", [
    ((), {"ual", "skw", "dal"}),
    (("UA",), {"ual"}),
    (("UAL", "SKW"), {"ual", "skw"}),
    (("ua", "dl"), {"ual", "dal"}),
    (("XX",), set()),
])
def test_airline_allowlist(entries, shown):
    fleet = [ac("ual", 1, callsign="UAL1544"), ac("skw", 2, callsign="SKW5432"), ac("dal", 3, callsign="DAL88"),
             ac("ga", 0.5, callsign="N172SP")]
    t = replace(T, airlines=entries)
    assert {c.aircraft.hex for c in candidates(fleet, *HOME, t)} == shown


def test_airline_allowlist_with_all_traffic():
    t = replace(T, commercial_only=False, airlines=("AAL",))
    fleet = [ac("aal", 1, callsign="AAL7"), ac("ga", 0.5, callsign="N172SP")]
    assert [c.aircraft.hex for c in candidates(fleet, *HOME, t)] == ["aal"]


def test_airline_blocklist_and_both():
    fleet = [ac("ual", 1, callsign="UAL1544"), ac("skw", 2, callsign="SKW5432"), ac("fdx", 3, callsign="FDX12")]
    hexes = lambda t: {c.aircraft.hex for c in candidates(fleet, *HOME, t)}
    assert hexes(replace(T, exclude_airlines=("FX",))) == {"ual", "skw"}
    assert hexes(replace(T, exclude_airlines=("FDX", "SKW"))) == {"ual"}
    assert hexes(replace(T, airlines=("UA", "SKW"), exclude_airlines=("SKW",))) == {"ual"}
