"""Live aircraft positions."""
from __future__ import annotations

from .readsb import AIRPLANES_LIVE, ADSB_LOL, ReadsbPointProvider

PROVIDERS = {"airplanes_live": AIRPLANES_LIVE, "adsb_lol": ADSB_LOL}


def make_provider(name: str, timeout: float = 5.0) -> ReadsbPointProvider:
    try:
        base = PROVIDERS[name]
    except KeyError:
        raise ValueError(f"unknown position provider {name!r}; choose from {', '.join(PROVIDERS)}") from None
    return ReadsbPointProvider(name, base, timeout)
