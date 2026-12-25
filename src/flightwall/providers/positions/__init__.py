"""Live aircraft positions."""
from __future__ import annotations

import os

from .readsb import ADSB_FI, ADSB_LOL, AIRPLANES_LIVE, ReadsbPointProvider

# name -> (URL template, minimum seconds between requests without / with an API key)
PROVIDERS = {
    "adsb_fi": (ADSB_FI, 0, 0),                 # 1 request/s allowed; we poll every 8 s
    "adsb_lol": (ADSB_LOL, 180, 150),          # 500/day without key (480 at 180 s); 1,000/day with
                                               # a key, shared with route lookups (cap 400)
    "airplanes_live": (AIRPLANES_LIVE, 0, 0),  # feeder-only since 2026-08
}
# Optional free adsb.lol key (https://www.adsb.lol/request), kept out of git:
# /etc/flightwall/secrets.env or the environment.
KEY_ENV = {"adsb_lol": "ADSBLOL_API_KEY"}


def make_provider(name: str, timeout: float = 5.0) -> ReadsbPointProvider:
    try:
        url, min_s, min_s_key = PROVIDERS[name]
    except KeyError:
        raise ValueError(f"unknown position provider {name!r}; choose from {', '.join(PROVIDERS)}") from None
    key = os.environ.get(KEY_ENV.get(name, ""), "").strip() or None
    return ReadsbPointProvider(name, url, timeout, min_interval_s=min_s_key if key else min_s, api_key=key)
