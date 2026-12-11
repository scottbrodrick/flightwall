"""Rendering: data -> native-resolution Pillow image, shared by the LED matrix and the simulator."""
from __future__ import annotations

from datetime import datetime

from PIL import Image

from ..models import DisplayState
from .layouts import render_idle, render_standard
from .theme import get_theme

PANEL_SIZE = 64


def canvas_size(panels: int, panel_size: int = PANEL_SIZE) -> tuple[int, int]:
    """Panels sit side by side in one row: 3 panels -> 192×64 (D-021)."""
    return panels * panel_size, panel_size


def render_frame(
    state: DisplayState | None,
    *,
    panels: int = 3,
    theme: str = "airport_board",
    now: datetime | None = None,
    radius_mi: float = 15.0,
    message: str | None = None,
) -> Image.Image:
    """Single entry point used by the app, the simulator and tests."""
    w, h = canvas_size(panels)
    t = get_theme(theme)
    if state is None:
        return render_idle(now or datetime.now(), t, radius_mi, w, h, message=message)
    return render_standard(state, t, w, h)


__all__ = ["render_frame", "canvas_size", "render_standard", "render_idle", "get_theme", "Image"]
