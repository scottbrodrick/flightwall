"""Output sinks for rendered frames. Every sink takes the same native-resolution Pillow image."""
from __future__ import annotations

from typing import Protocol

from PIL import Image


class Display(Protocol):
    def show(self, frame: Image.Image) -> None: ...
    def set_brightness(self, percent: int) -> None: ...
    def close(self) -> None: ...


class NullDisplay:
    """Discards frames (tests, headless runs). Keeps the last frame for inspection."""

    def __init__(self) -> None:
        self.last: Image.Image | None = None
        self.brightness = 100

    def show(self, frame: Image.Image) -> None:
        self.last = frame.copy()

    def set_brightness(self, percent: int) -> None:
        self.brightness = percent

    def close(self) -> None:
        pass
