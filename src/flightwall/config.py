"""Configuration loading (TOML). Only the sections the code uses so far are modelled.

Search order: $FLIGHTWALL_CONFIG, /etc/flightwall/flightwall.toml, <repo>/config/flightwall.toml,
<repo>/config/flightwall.example.toml. Unknown keys are ignored; missing keys take the defaults below.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class MatrixConfig:
    rows: int = 64
    cols: int = 64
    chain_length: int = 1
    parallel: int = 3
    hardware_mapping: str = "regular"
    gpio_slowdown: int = 4
    pwm_bits: int = 11
    brightness: int = 60
    panel_type: str = ""
    row_address_type: int = 0
    multiplexing: int = 0
    limit_refresh_hz: int = 0
    drop_privileges: bool = True
    # Which display panel each bonnet port drives, 1 = leftmost. Index 0 is port 1.
    # Scott's bench rig (2026-12-11): port 1 -> center, port 2 -> left, port 3 -> right.
    port_panels: tuple[int, ...] = (2, 1, 3)

    def __post_init__(self) -> None:
        if sorted(self.port_panels) != list(range(1, self.parallel + 1)):
            raise ValueError(
                f"matrix.port_panels must list each panel 1..{self.parallel} exactly once, got {list(self.port_panels)}"
            )


@dataclass(frozen=True)
class LocationConfig:
    # Placeholder (central Naperville). The real home location lives only in the local,
    # git-ignored config/flightwall.toml or /etc/flightwall/flightwall.toml.
    latitude: float = 41.7508
    longitude: float = -88.1535
    timezone: str = "America/Chicago"

    def __post_init__(self) -> None:
        if not (-90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
            raise ValueError(f"location: invalid coordinates {self.latitude}, {self.longitude}")


@dataclass(frozen=True)
class TrackingConfig:
    radius_miles: float = 15.0                # D-029 (Scott)
    min_altitude_ft: int = 0
    max_altitude_ft: int = 45000
    include_ground: bool = False
    categories: tuple[str, ...] = ()          # empty = all ADS-B emitter categories
    include_military: bool = True
    # D-025: only airline flights (ICAO airline prefix + flight number, e.g. UAL1544, FDX12).
    # Hides private/GA (N-number callsigns), military and helicopters.
    commercial_only: bool = True
    # Airline-style callsigns that are really private/charter business jets (fractional owners).
    # Also Civil Air Patrol (CAP), whose callsigns look like airline flights (CAP1234).
    exclude_operators: tuple[str, ...] = ("EJA", "LXJ", "VJT", "EJM", "XOJ", "CAP")
    # D-031: only these airlines (callsign codes, ICAO "UAL" or IATA "UA"). Empty = every airline.
    # Regional flights count under the regional carrier's own code (SKW, ENY, RPA, ...).
    airlines: tuple[str, ...] = ()
    exclude_airlines: tuple[str, ...] = ()     # D-031: never show these (same code formats)
    stale_after_seconds: float = 30
    # D-033: skip flights whose route is unknown or doesn't fit, in favour of the closest flight
    # that has one; if no flight in range has a route, show the closest anyway.
    prefer_flights_with_route: bool = True
    switch_hysteresis_miles: float = 0.5
    min_dwell_seconds: float = 10              # D-032: closer flight takes over within ~15 s


@dataclass(frozen=True)
class ProvidersConfig:
    position: str = "adsb_fi"                 # D-027: airplanes.live went feeder-only
    position_fallback: str = "adsb_lol"
    metadata: str = "adsbdb"
    poll_interval_seconds: float = 5            # D-032; adsb.fi allows 1/s, adsb.lol paced separately
    request_timeout_seconds: float = 5


@dataclass(frozen=True)
class DisplayConfig:
    brightness: int = 60
    night_dimming: bool = True
    night_brightness: int = 15
    night_start: str = "22:00"
    night_end: str = "06:30"
    layout: str = "standard"
    theme: str = "airport_board"
    idle_mode: str = "clock"
    idle_message: str = ""


@dataclass(frozen=True)
class Config:
    matrix: MatrixConfig = field(default_factory=MatrixConfig)
    location: LocationConfig = field(default_factory=LocationConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    providers: ProvidersConfig = field(default_factory=ProvidersConfig)
    display: DisplayConfig = field(default_factory=DisplayConfig)
    path: Path | None = None

    @property
    def is_placeholder_location(self) -> bool:
        d = LocationConfig()
        return (self.location.latitude, self.location.longitude) == (d.latitude, d.longitude)


def find_config() -> Path | None:
    candidates = [os.environ.get("FLIGHTWALL_CONFIG"), "/etc/flightwall/flightwall.toml",
                  REPO / "config" / "flightwall.toml", REPO / "config" / "flightwall.example.toml"]
    for c in candidates:
        if c and Path(c).is_file():
            return Path(c)
    return None


def _section(cls, data: dict):
    known = {f.name for f in fields(cls)}
    kw = {k: v for k, v in data.items() if k in known}
    if "port_panels" in kw:
        kw["port_panels"] = tuple(int(x) for x in kw["port_panels"])
    if "categories" in kw:
        kw["categories"] = tuple(str(x).upper() for x in kw["categories"])
    for key in ("airlines", "exclude_airlines"):
        if key in kw:
            kw[key] = tuple(str(x).strip().upper() for x in kw[key] if str(x).strip())
    if "exclude_operators" in kw:
        kw["exclude_operators"] = tuple(str(x).upper() for x in kw["exclude_operators"])
    return cls(**kw)


def load_config(path: Path | None = None) -> Config:
    path = path or find_config()
    if path is None:
        return Config()
    data = tomllib.loads(Path(path).read_text())
    display = data.get("display", {})
    matrix = dict(data.get("matrix", {}))
    if "brightness" in display and "brightness" not in matrix:
        matrix["brightness"] = display["brightness"]
    return Config(
        matrix=_section(MatrixConfig, matrix),
        location=_section(LocationConfig, data.get("location", {})),
        tracking=_section(TrackingConfig, data.get("tracking", {})),
        providers=_section(ProvidersConfig, data.get("providers", {})),
        display=_section(DisplayConfig, display),
        path=Path(path),
    )
