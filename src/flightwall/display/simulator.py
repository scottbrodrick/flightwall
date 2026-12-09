"""Virtual LED display: turns a native frame into a picture of the physical panels.

What it models
* **Individual LEDs**: each pixel is drawn as a round emitter on a black panel face, with unlit
  LEDs faintly visible, at the real 3 mm pitch (P3) and a configurable emitter size.
* **Panel boundaries**: panels are drawn as separate 64×64 tiles; optional boundary marks, labels
  (port numbers) and a physical seam gap.
* **Physical dimensions**: the image has a known scale (pixels per mm), a millimetre ruler and
  the overall size; the HTML viewer can show it at true size after a one-time screen calibration.
* **Available colors**: rpi-rgb-led-matrix scales each channel by brightness, applies CIE1931
  luminance correction and quantises to ``pwm_bits`` levels. The simulator applies the same steps,
  so dark colors look as dim as they will on the panel, then encodes the light for your monitor.
  An optional smoked-acrylic transmission factor dims everything further.

It is an approximation of light output, not a photometric model; final color tuning happens on
the real panels (TESTING.md, Phase 3).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont


@dataclass(frozen=True)
class SimConfig:
    panels: int = 2
    panel_px: int = 64
    pitch_mm: float = 3.0
    led_diameter_mm: float = 1.6        # visible lit area of an SMD2121 emitter at P3 (approx.)
    seam_gap_mm: float = 0.0            # extra gap between panels (0 = perfect butt joint)
    px_per_mm: float = 4.0              # output resolution: 4 px/mm -> 12 px per LED
    brightness: int = 100               # percent, like the library's --led-brightness
    pwm_bits: int = 11
    luminance_correct: bool = True      # library default
    acrylic_transmission: float = 1.0   # 1.0 = no front panel; smoked acrylic is often 0.3-0.6
    glow: bool = True
    show_boundaries: bool = True
    annotate: bool = True               # ruler, labels and dimensions around the panels

    @property
    def width_px(self) -> int:
        return self.panels * self.panel_px

    @property
    def height_px(self) -> int:
        return self.panel_px

    @property
    def width_mm(self) -> float:
        return self.width_px * self.pitch_mm + (self.panels - 1) * self.seam_gap_mm

    @property
    def height_mm(self) -> float:
        return self.height_px * self.pitch_mm


# ---- color pipeline --------------------------------------------------------------------------

def _cie1931(lightness: float) -> float:
    """CIE1931 lightness (0..1) -> relative luminance (0..1), as rpi-rgb-led-matrix uses."""
    L = lightness * 100.0
    return L / 902.3 if L <= 8 else ((L + 16.0) / 116.0) ** 3


def _linear_to_srgb(y: float) -> float:
    return 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055


def channel_lut(cfg: SimConfig) -> list[int]:
    """8-bit frame value -> 8-bit sRGB value showing the same light on a monitor."""
    levels = (1 << cfg.pwm_bits) - 1
    lut = []
    for v in range(256):
        x = v / 255.0 * cfg.brightness / 100.0
        y = _cie1931(x) if cfg.luminance_correct else x
        y = round(y * levels) / levels                     # PWM quantisation
        y *= cfg.acrylic_transmission
        lut.append(round(255 * _linear_to_srgb(min(1.0, y))))
    return lut


def panel_light(frame: Image.Image, cfg: SimConfig) -> Image.Image:
    """Per-LED colors as they will appear (monitor sRGB), still one pixel per LED."""
    lut = channel_lut(cfg)
    return frame.convert("RGB").point(lut * 3)


# ---- LED face ------------------------------------------------------------------------------

def _dot_tile(cell: int, diameter: float, ss: int = 4) -> Image.Image:
    """Grayscale cell×cell mask with an anti-aliased round emitter in the middle."""
    big = Image.new("L", (cell * ss, cell * ss), 0)
    r = diameter * ss / 2
    c = cell * ss / 2
    ImageDraw.Draw(big).ellipse((c - r, c - r, c + r, c + r), fill=255)
    return big.resize((cell, cell), Image.LANCZOS)


def render_panels(frame: Image.Image, cfg: SimConfig) -> Image.Image:
    """Draw the LED face of all panels (no annotations)."""
    if frame.size != (cfg.width_px, cfg.height_px):
        raise ValueError(f"frame is {frame.size}, simulator expects {(cfg.width_px, cfg.height_px)}")
    cell = max(3, round(cfg.pitch_mm * cfg.px_per_mm))
    gap = round(cfg.seam_gap_mm * cfg.px_per_mm)
    mask = _dot_tile(cell, cfg.led_diameter_mm * cfg.px_per_mm)
    off_mask = mask.point(lambda a: a * 22 // 255)          # unlit LEDs: faint dark-grey dots
    light = panel_light(frame, cfg)

    pw = cfg.panel_px * cell
    out_w = cfg.panels * pw + (cfg.panels - 1) * gap
    out = Image.new("RGB", (out_w, pw), (6, 6, 7))
    for i in range(cfg.panels):
        tile_src = light.crop((i * cfg.panel_px, 0, (i + 1) * cfg.panel_px, cfg.panel_px))
        big = tile_src.resize((pw, pw), Image.NEAREST)
        m = Image.new("L", (pw, pw))
        om = Image.new("L", (pw, pw))
        for y in range(0, pw, cell):
            for x in range(0, pw, cell):
                m.paste(mask, (x, y))
                om.paste(off_mask, (x, y))
        lit = ImageChops.multiply(big, Image.merge("RGB", (m, m, m)))
        face = Image.new("RGB", (pw, pw), (6, 6, 7))
        face.paste((40, 40, 44), (0, 0), om)
        face = ImageChops.lighter(face, lit)
        if cfg.glow:
            halo = lit.filter(ImageFilter.GaussianBlur(cell * 0.6))
            face = ImageChops.add(face, ImageChops.multiply(halo, Image.new("RGB", halo.size, (110, 110, 110))))
        out.paste(face, (i * (pw + gap), 0))
    if cfg.show_boundaries and cfg.panels > 1:
        d = ImageDraw.Draw(out)
        for i in range(1, cfg.panels):
            x = i * (pw + gap) - gap // 2 - (0 if gap else 1)
            d.line((x, 0, x, pw), fill=(120, 25, 25), width=max(1, gap or 1))
    return out


# ---- annotations (Pillow's built-in font: ASCII only, works on any computer) ---------------------------------------------------------------------------

def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def render_simulation(frame: Image.Image, cfg: SimConfig = SimConfig(), title: str | None = None) -> Image.Image:
    """LED face plus ruler, panel labels and physical size."""
    face = render_panels(frame, cfg)
    if not cfg.annotate:
        return face
    ppm = face.width / cfg.width_mm
    m_left, m_top, m_bottom = 40, 46, 44
    W, H = face.width + m_left + 30, face.height + m_top + m_bottom
    img = Image.new("RGB", (W, H), (24, 24, 28))
    img.paste(face, (m_left, m_top))
    d = ImageDraw.Draw(img)
    f, fs = _font(14), _font(12)
    grey, dim = (190, 190, 195), (110, 110, 118)

    # title
    d.text((m_left, 6), title or "FlightWall simulator", fill=(235, 235, 240), font=f)
    spec = (f"{cfg.width_px} x {cfg.height_px} px  |  {cfg.panels} x P{cfg.pitch_mm:g} panels  |  "
            f"{cfg.width_mm:.0f} x {cfg.height_mm:.0f} mm ({cfg.width_mm / 25.4:.1f} x {cfg.height_mm / 25.4:.1f} in)"
            f"  |  brightness {cfg.brightness}%"
            + (f"  |  smoked acrylic {cfg.acrylic_transmission:.0%}" if cfg.acrylic_transmission < 1 else ""))
    d.text((m_left, 24), spec, fill=dim, font=fs)

    # horizontal ruler (bottom) every 10 mm, labels every 50 mm
    y0 = m_top + face.height + 4
    for mm in range(0, int(cfg.width_mm) + 1, 10):
        x = m_left + round(mm * ppm)
        long = mm % 50 == 0
        d.line((x, y0, x, y0 + (10 if long else 5)), fill=grey if long else dim)
        if long:
            d.text((x + 2, y0 + 8), f"{mm}", fill=dim, font=fs)
    d.text((m_left + face.width - 30, y0 + 22), "mm", fill=dim, font=fs)
    # vertical ruler (left)
    for mm in range(0, int(cfg.height_mm) + 1, 10):
        y = m_top + round(mm * ppm)
        long = mm % 50 == 0
        d.line((m_left - 4 - (10 if long else 5), y, m_left - 4, y), fill=grey if long else dim)
        if long and mm:
            d.text((2, y - 7), f"{mm}", fill=dim, font=fs)

    # panel labels under the ruler
    pw = face.width / cfg.panels
    for i in range(cfg.panels):
        label = f"Panel {i + 1}  |  bonnet port {i + 1}  |  x {i * cfg.panel_px}-{(i + 1) * cfg.panel_px - 1}"
        tw = d.textlength(label, font=fs)
        d.text((m_left + pw * i + (pw - tw) / 2, y0 + 22), label, fill=(150, 70, 70) if cfg.show_boundaries else dim, font=fs)
    return img


def save_simulation(frame: Image.Image, path: Path, cfg: SimConfig = SimConfig(), title: str | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    render_simulation(frame, cfg, title).save(path)
    return path


class SimulatorDisplay:
    """Display sink that writes each frame as a simulated-panel PNG (used by the app on a computer)."""

    def __init__(self, path: Path, cfg: SimConfig = SimConfig()) -> None:
        self.path = Path(path)
        self.cfg = cfg

    def show(self, frame: Image.Image) -> None:
        tmp = self.path.with_suffix(".tmp.png")
        save_simulation(frame, tmp, self.cfg)
        tmp.replace(self.path)          # atomic: viewers never read a half-written file

    def set_brightness(self, percent: int) -> None:
        self.cfg = SimConfig(**{**self.cfg.__dict__, "brightness": int(percent)})

    def close(self) -> None:
        pass
