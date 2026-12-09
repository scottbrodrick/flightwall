"""Physical LED matrix output through hzeller/rpi-rgb-led-matrix (Pi only).

With one panel per bonnet port (``--led-parallel=N``, D-004) the library exposes a canvas that is
64 px wide and 64×N px tall: port 1 is the top 64 rows, port 2 the next 64, and so on. Our frames
are N×64 px wide and 64 px tall (panels side by side), so each 64×64 slice is moved to its port's
rows before sending. :func:`retile_for_parallel` is pure and unit-tested on any computer.
"""
from __future__ import annotations

from PIL import Image


def retile_for_parallel(frame: Image.Image, panel_size: int = 64) -> Image.Image:
    """Turn a (N·64)×64 side-by-side frame into a 64×(N·64) port-stacked canvas image."""
    w, h = frame.size
    if h != panel_size or w % panel_size:
        raise ValueError(f"frame must be N*{panel_size} x {panel_size}, got {w}x{h}")
    n = w // panel_size
    out = Image.new("RGB", (panel_size, panel_size * n))
    for i in range(n):
        out.paste(frame.crop((i * panel_size, 0, (i + 1) * panel_size, panel_size)), (0, i * panel_size))
    return out


class MatrixDisplay:
    """Sends frames to the panels. Options mirror the [matrix] section of flightwall.toml."""

    def __init__(self, *, rows: int = 64, cols: int = 64, chain_length: int = 1, parallel: int = 2,
                 hardware_mapping: str = "regular", gpio_slowdown: int = 4, pwm_bits: int = 11,
                 brightness: int = 60, panel_type: str = "", row_address_type: int = 0,
                 multiplexing: int = 0, limit_refresh_hz: int = 0) -> None:
        from rgbmatrix import RGBMatrix, RGBMatrixOptions  # type: ignore[import-not-found]  # Pi only

        o = RGBMatrixOptions()
        o.rows, o.cols, o.chain_length, o.parallel = rows, cols, chain_length, parallel
        o.hardware_mapping = hardware_mapping
        o.gpio_slowdown = gpio_slowdown
        o.pwm_bits = pwm_bits
        o.brightness = brightness
        o.row_address_type = row_address_type
        o.multiplexing = multiplexing
        o.limit_refresh_rate_hz = limit_refresh_hz
        if panel_type:
            o.panel_type = panel_type
        o.drop_privileges = True
        self.panel_size = cols
        self._matrix = RGBMatrix(options=o)
        self._canvas = self._matrix.CreateFrameCanvas()

    def show(self, frame: Image.Image) -> None:
        self._canvas.SetImage(retile_for_parallel(frame.convert("RGB"), self.panel_size))
        self._canvas = self._matrix.SwapOnVSync(self._canvas)

    def set_brightness(self, percent: int) -> None:
        self._matrix.brightness = max(0, min(100, int(percent)))

    def close(self) -> None:
        self._matrix.Clear()
