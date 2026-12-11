"""Plain data classes shared by providers, selection and rendering.

Every optional field uses ``None`` to mean *unknown*. Renderers must never substitute a guessed
value for ``None`` (spec §5, D-010): unknown data is either omitted or shown as an em dash.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class FlightPhase(str, Enum):
    CLIMBING = "climbing"
    CRUISING = "cruising"
    DESCENDING = "descending"
    LEVEL = "level"          # level flight below cruise altitude (e.g. pattern, holding)
    ON_GROUND = "on_ground"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Aircraft:
    """One position report (fast-changing data)."""

    hex: str                                  # ICAO 24-bit address, lowercase hex
    lat: float
    lon: float
    callsign: str | None = None               # e.g. "UAL1544" (trimmed)
    registration: str | None = None           # e.g. "N12345"
    type_code: str | None = None              # ICAO type designator, e.g. "B738"
    altitude_ft: int | None = None            # barometric altitude
    ground_speed_kt: float | None = None
    track_deg: float | None = None            # ground track, degrees true
    vertical_rate_fpm: int | None = None
    on_ground: bool = False
    category: str | None = None               # ADS-B emitter category, e.g. "A3"
    military: bool = False
    seen_pos_s: float | None = None           # seconds since last position update
    description: str | None = None            # provider's type text, e.g. "BOEING 737-800"
    operator: str | None = None               # provider's owner/operator text, if any


@dataclass(frozen=True)
class AircraftInfo:
    """Static aircraft data (cached for weeks)."""

    manufacturer: str | None = None           # "Boeing"
    model: str | None = None                  # "737-800"
    registration: str | None = None
    owner: str | None = None                  # registered owner / operator


@dataclass(frozen=True)
class Airline:
    icao: str | None = None                   # "UAL"
    iata: str | None = None                   # "UA"
    name: str | None = None                   # "United Airlines"


@dataclass(frozen=True)
class Airport:
    iata: str | None = None                   # "ORD"
    icao: str | None = None                   # "KORD"
    city: str | None = None                   # "Chicago"


@dataclass(frozen=True)
class Route:
    origin: Airport | None = None
    destination: Airport | None = None


@dataclass(frozen=True)
class DisplayState:
    """Everything a layout needs to draw one aircraft. Built by the app; consumed by render."""

    aircraft: Aircraft
    distance_mi: float | None = None
    bearing_deg: float | None = None          # from home to aircraft
    phase: FlightPhase = FlightPhase.UNKNOWN
    info: AircraftInfo = field(default_factory=AircraftInfo)
    airline: Airline | None = None
    route: Route | None = None

    @property
    def ident(self) -> str | None:
        """Best identifier for the big line: IATA flight number, else callsign, else registration."""
        cs = (self.aircraft.callsign or "").strip() or None
        if cs and self.airline and self.airline.icao and self.airline.iata and cs.startswith(self.airline.icao):
            number = cs[len(self.airline.icao):]
            if number.isalnum() and number[:1].isdigit():
                return f"{self.airline.iata}{number}"
        return cs or self.registration

    @property
    def registration(self) -> str | None:
        return self.aircraft.registration or self.info.registration
