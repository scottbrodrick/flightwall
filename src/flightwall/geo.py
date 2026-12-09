"""Distance and bearing calculations between the home location and aircraft.

All functions are pure and dependency-free so they can be unit-tested anywhere.
"""
from __future__ import annotations

import math

EARTH_RADIUS_MILES = 3958.7613  # IUGG mean Earth radius (6371.0088 km)
MILES_PER_NM = 1.150779

_COMPASS_16 = (
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
)
_COMPASS_8 = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def _check_coords(lat: float, lon: float) -> None:
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise ValueError(f"invalid coordinates: {lat}, {lon}")
    if math.isnan(lat) or math.isnan(lon):
        raise ValueError("coordinates must not be NaN")


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (horizontal) distance in statute miles."""
    _check_coords(lat1, lon1)
    _check_coords(lat2, lon2)
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, degrees true, in [0, 360)."""
    _check_coords(lat1, lon1)
    _check_coords(lat2, lon2)
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(x, y)) % 360.0


def compass_point(degrees: float, points: int = 8) -> str:
    """Convert a heading/bearing in degrees to a compass label (8 or 16 points)."""
    if points not in (8, 16):
        raise ValueError("points must be 8 or 16")
    if degrees is None or math.isnan(degrees):
        raise ValueError("degrees must be a number")
    names = _COMPASS_16 if points == 16 else _COMPASS_8
    step = 360.0 / points
    return names[int(((degrees % 360.0) + step / 2) // step) % points]


def nm_to_miles(nm: float) -> float:
    return nm * MILES_PER_NM


def miles_to_nm(miles: float) -> float:
    return miles / MILES_PER_NM
