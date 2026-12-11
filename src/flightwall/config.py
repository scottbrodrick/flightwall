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
class Config:
    matrix: MatrixConfig = field(default_factory=MatrixConfig)
    path: Path | None = None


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
    return Config(matrix=_section(MatrixConfig, matrix), path=Path(path))
