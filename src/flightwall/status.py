"""Climb / cruise / descent classification from ADS-B vertical rate."""
from __future__ import annotations

from .models import FlightPhase

VERTICAL_DEADBAND_FPM = 300      # |rate| below this counts as level flight
CRUISE_MIN_ALTITUDE_FT = 18000   # level at/above FL180 is "cruising"; below is just "level"


def classify_phase(
    altitude_ft: int | None,
    vertical_rate_fpm: int | None,
    on_ground: bool = False,
) -> FlightPhase:
    if on_ground:
        return FlightPhase.ON_GROUND
    if vertical_rate_fpm is None:
        return FlightPhase.UNKNOWN
    if vertical_rate_fpm >= VERTICAL_DEADBAND_FPM:
        return FlightPhase.CLIMBING
    if vertical_rate_fpm <= -VERTICAL_DEADBAND_FPM:
        return FlightPhase.DESCENDING
    if altitude_ft is not None and altitude_ft >= CRUISE_MIN_ALTITUDE_FT:
        return FlightPhase.CRUISING
    return FlightPhase.LEVEL
