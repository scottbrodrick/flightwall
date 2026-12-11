"""Physical LED matrix output through hzeller/rpi-rgb-led-matrix (Pi only).

With one panel per bonnet port (``--led-parallel=N``, D-004) the library exposes a canvas that is
64 px wide and 64×N px tall: port 1 is the top 64 rows, port 2 the next 64, and so on. Our frames
are N×64 px wide and 64 px tall (panels side by side). Each 64×64 slice is moved to the rows of
the port that drives that panel. Which port drives which panel depends on the cabling, so it is
configured (``[matrix] port_panels``); on Scott's rig port 1 = center, 2 = left, 3 = right.
:func:`retile_for_parallel` is pure and unit-tested on any computer.
"""
from __future__ import annotations

from collections.abc import Sequence

from PIL import Image


def retile_for_parallel(frame: Image.Image, panel_size: int = 64,
                        port_panels: Sequence[int] | None = None) -> Image.Image:
    """Turn a (N·64)×64 side-by-side frame into the 64×(N·64) port-stacked canvas image.

    ``port_panels[p]`` is the display panel (1 = leftmost) driven by bonnet port p+1.
    Default: port 1 = leftmost panel, port 2 = next, ...
    """
    w, h = frame.size
    if h != panel_size or w % panel_size:
        raise ValueError(f"frame must be N*{panel_size} x {panel_size}, got {w}x{h}")
    n = w // panel_size
    order = list(port_panels) if port_panels is not None else list(range(1, n + 1))
    if sorted(order) != list(range(1, n + 1)):
        raise ValueError(f"port_panels must list panels 1..{n} once each, got {order}")
    out = Image.new("RGB", (panel_size, panel_size * n))
    for port, panel in enumerate(order):
        x = (panel - 1) * panel_size
        out.paste(frame.crop((x, 0, x + panel_size, panel_size)), (0, port * panel_size))
    return out


def port_for_panel(panel: int, port_panels: Sequence[int]) -> int:
    """Bonnet port number (1-based) that drives display panel ``panel`` (1 = leftmost)."""
    return list(port_panels).index(panel) + 1


class MatrixDisplay:
    """Sends frames to the panels. Options come from the [matrix] section of flightwall.toml.

    Render everything you need (fonts, logos) before creating this object when running as root:
    the library drops root privileges after start-up and may then be unable to read files in
    your home folder.
    """

    def __init__(self, cfg=None) -> None:
        from rgbmatrix import RGBMatrix, RGBMatrixOptions  # type: ignore[import-not-found]  # Pi only

        from ..config import MatrixConfig

        cfg = cfg or MatrixConfig()
        o = RGBMatrixOptions()
        o.rows, o.cols, o.chain_length, o.parallel = cfg.rows, cfg.cols, cfg.chain_length, cfg.parallel
        o.hardware_mapping = cfg.hardware_mapping
        o.gpio_slowdown = cfg.gpio_slowdown
        o.pwm_bits = cfg.pwm_bits
        o.brightness = cfg.brightness
        o.row_address_type = cfg.row_address_type
        o.multiplexing = cfg.multiplexing
        o.limit_refresh_rate_hz = cfg.limit_refresh_hz
        if cfg.panel_type:
            o.panel_type = cfg.panel_type
        o.drop_privileges = cfg.drop_privileges
        self.cfg = cfg
        self._matrix = RGBMatrix(options=o)
        self._canvas = self._matrix.CreateFrameCanvas()

    def show(self, frame: Image.Image) -> None:
        img = retile_for_parallel(frame.convert("RGB"), self.cfg.cols, self.cfg.port_panels)
        self._canvas.SetImage(img)
        self._canvas = self._matrix.SwapOnVSync(self._canvas)

    def set_brightness(self, percent: int) -> None:
        self._matrix.brightness = max(0, min(100, int(percent)))

    def close(self) -> None:
        self._matrix.Clear()
