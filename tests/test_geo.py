import math

import pytest

from flightwall.geo import (
    compass_point,
    haversine_miles,
    initial_bearing_deg,
    miles_to_nm,
    nm_to_miles,
)

NAPERVILLE = (41.7508, -88.1535)
ORD = (41.9786, -87.9048)  # O'Hare airport reference point


def test_zero_distance():
    assert haversine_miles(*NAPERVILLE, *NAPERVILLE) == 0.0


def test_naperville_to_ohare_about_20_miles():
    d = haversine_miles(*NAPERVILLE, *ORD)
    assert 19.5 < d < 21.0


def test_one_degree_latitude_is_about_69_miles():
    assert haversine_miles(41.0, -88.0, 42.0, -88.0) == pytest.approx(69.09, abs=0.1)


def test_distance_symmetric():
    assert haversine_miles(*NAPERVILLE, *ORD) == pytest.approx(haversine_miles(*ORD, *NAPERVILLE))


def test_antimeridian_crossing():
    assert haversine_miles(0.0, 179.9, 0.0, -179.9) == pytest.approx(13.82, abs=0.05)


@pytest.mark.parametrize(
    "dest,expected",
    [((42.75, -88.1535), 0.0), ((40.75, -88.1535), 180.0)],
)
def test_bearing_cardinal(dest, expected):
    assert initial_bearing_deg(*NAPERVILLE, *dest) == pytest.approx(expected, abs=0.01)


def test_bearing_east_and_west():
    assert initial_bearing_deg(*NAPERVILLE, 41.7508, -87.0) == pytest.approx(90.0, abs=0.5)
    assert initial_bearing_deg(*NAPERVILLE, 41.7508, -89.0) == pytest.approx(270.0, abs=0.5)


def test_ohare_is_northeast():
    assert compass_point(initial_bearing_deg(*NAPERVILLE, *ORD)) == "NE"


@pytest.mark.parametrize(
    "deg,eight,sixteen",
    [(0, "N", "N"), (359.9, "N", "N"), (22.4, "N", "NNE"), (45, "NE", "NE"),
     (90, "E", "E"), (180, "S", "S"), (271, "W", "W"), (-90, "W", "W"), (720, "N", "N")],
)
def test_compass(deg, eight, sixteen):
    assert compass_point(deg) == eight
    assert compass_point(deg, 16) == sixteen


@pytest.mark.parametrize("bad", [(91, 0), (0, 181), (math.nan, 0)])
def test_invalid_coordinates_rejected(bad):
    with pytest.raises(ValueError):
        haversine_miles(*bad, 0, 0)


def test_compass_rejects_nan():
    with pytest.raises(ValueError):
        compass_point(math.nan)


def test_unit_roundtrip():
    assert miles_to_nm(nm_to_miles(5.0)) == pytest.approx(5.0)
    assert nm_to_miles(1.0) == pytest.approx(1.150779)
