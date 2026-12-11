"""Color themes. Colors are 8-bit sRGB as sent to the panel (before brightness scaling).

Spec §4: amber/gold airport codes, light blue statistics, white primary info, green tracking status.
Values are a starting point; tune them on the real panels behind the smoked acrylic (Phase 3).
"""
from __future__ import annotations

from dataclasses import dataclass

Color = tuple[int, int, int]


@dataclass(frozen=True)
class Theme:
    name: str
    background: Color = (0, 0, 0)
    primary: Color = (255, 255, 255)       # flight number, aircraft type
    secondary: Color = (150, 150, 150)     # airline name, city names
    airport: Color = (255, 170, 0)         # IATA codes (amber/gold)
    stats: Color = (80, 170, 255)          # altitude, speed, heading, distance (light blue)
    status: Color = (0, 210, 80)           # tracking status (green)
    status_down: Color = (0, 210, 80)      # descending (same green by default)
    icon: Color = (255, 255, 255)          # airplane icon between airports
    rule: Color = (40, 40, 40)             # thin divider lines
    unknown: Color = (90, 90, 90)          # "—" for missing data


THEMES: dict[str, Theme] = {
    "airport_board": Theme("airport_board"),
    # Slightly warmer white and dimmer grey, easier on the eyes at night.
    "night": Theme(
        "night",
        primary=(220, 200, 170),
        secondary=(110, 100, 85),
        airport=(220, 130, 0),
        stats=(60, 120, 190),
        status=(0, 150, 60),
        status_down=(0, 150, 60),
        icon=(200, 190, 170),
        rule=(25, 25, 25),
        unknown=(70, 65, 60),
    ),
}


def get_theme(name: str) -> Theme:
    return THEMES.get(name, THEMES["airport_board"])
