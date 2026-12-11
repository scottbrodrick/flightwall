"""Load sample flights (sim/sample_flights.json) into DisplayState objects for the simulator and tests."""
from __future__ import annotations

import json
from pathlib import Path

from ..geo import haversine_miles, initial_bearing_deg
from ..models import Aircraft, AircraftInfo, Airline, Airport, DisplayState, Route
from ..status import classify_phase

SAMPLES_PATH = Path(__file__).with_name("sample_flights.json")


def _airport(d: dict | None) -> Airport | None:
    return Airport(**d) if d else None


def build_state(rec: dict, home_lat: float, home_lon: float) -> DisplayState:
    a = Aircraft(**rec["aircraft"])
    route = None
    if rec.get("route"):
        route = Route(_airport(rec["route"].get("origin")), _airport(rec["route"].get("destination")))
    return DisplayState(
        aircraft=a,
        distance_mi=haversine_miles(home_lat, home_lon, a.lat, a.lon),
        bearing_deg=initial_bearing_deg(home_lat, home_lon, a.lat, a.lon),
        phase=classify_phase(a.altitude_ft, a.vertical_rate_fpm, a.on_ground),
        info=AircraftInfo(**(rec.get("info") or {})),
        airline=Airline(**rec["airline"]) if rec.get("airline") else None,
        route=route,
    )


def load_samples(path: Path = SAMPLES_PATH) -> dict[str, DisplayState]:
    data = json.loads(path.read_text())
    home = data["home"]
    return {rec["id"]: build_state(rec, home["lat"], home["lon"]) for rec in data["flights"]}
