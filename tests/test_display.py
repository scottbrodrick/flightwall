from PIL import Image

from flightwall.display import NullDisplay
from flightwall.display.matrix import retile_for_parallel
from flightwall.display.simulator import SimConfig, channel_lut, panel_light, render_panels, render_simulation
from flightwall.render import render_frame
from flightwall.sim.samples import load_samples

import pytest


def _two_color_frame(n=2):
    img = Image.new("RGB", (64 * n, 64))
    for i in range(n):
        img.paste((10 * (i + 1), 0, 0), (64 * i, 0, 64 * (i + 1), 64))
    return img


def test_retile_stacks_panels_by_port():
    out = retile_for_parallel(_two_color_frame(2))
    assert out.size == (64, 128)
    assert out.getpixel((0, 0)) == (10, 0, 0)      # left panel -> port 1 (top)
    assert out.getpixel((63, 127)) == (20, 0, 0)   # right panel -> port 2


def test_retile_three_panels():
    out = retile_for_parallel(_two_color_frame(3))
    assert out.size == (64, 192) and out.getpixel((5, 130)) == (30, 0, 0)


def test_retile_rejects_bad_size():
    with pytest.raises(ValueError):
        retile_for_parallel(Image.new("RGB", (100, 64)))


def test_lut_endpoints_and_monotonic():
    lut = channel_lut(SimConfig())
    assert lut[0] == 0 and lut[255] == 255
    assert all(a <= b for a, b in zip(lut, lut[1:]))


def test_brightness_and_acrylic_dim_output():
    full = channel_lut(SimConfig())[255]
    assert channel_lut(SimConfig(brightness=50))[255] < full
    assert channel_lut(SimConfig(acrylic_transmission=0.5))[255] < full


def test_simulator_geometry_matches_physical_size():
    cfg = SimConfig(px_per_mm=4.0)
    face = render_panels(_two_color_frame(3), cfg)
    assert face.size == (192 * 12, 64 * 12)       # 3 mm pitch * 4 px/mm = 12 px per LED
    assert cfg.width_mm == 576 and cfg.height_mm == 192


def test_simulator_led_centre_has_frame_color():
    frame = Image.new("RGB", (192, 64))
    frame.putpixel((70, 10), (255, 0, 0))
    cfg = SimConfig(glow=False, show_boundaries=False)
    face = render_panels(frame, cfg)
    r, g, b = face.getpixel((70 * 12 + 6, 10 * 12 + 6))
    assert r > 200 and g < 30 and b < 30
    assert face.getpixel((70 * 12, 10 * 12))[0] < 60   # between LEDs stays dark


def test_seam_gap_widens_image():
    face = render_panels(_two_color_frame(3), SimConfig(seam_gap_mm=2.0, px_per_mm=4.0))
    assert face.width == 192 * 12 + 2 * 8


def test_simulation_renders_every_sample():
    for state in load_samples().values():
        img = render_simulation(render_frame(state))
        assert img.width > 192 * 12


def test_panel_light_is_per_led():
    assert panel_light(_two_color_frame(3), SimConfig()).size == (192, 64)


def test_null_display_keeps_last_frame():
    d = NullDisplay()
    f = _two_color_frame()
    d.show(f)
    assert d.last.size == f.size
