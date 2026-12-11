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


def test_retile_with_scotts_port_order():
    # port 1 -> center, port 2 -> left, port 3 -> right
    out = retile_for_parallel(_two_color_frame(3), port_panels=[2, 1, 3])
    assert out.getpixel((0, 0)) == (20, 0, 0)       # port 1 rows show the center panel
    assert out.getpixel((0, 64)) == (10, 0, 0)      # port 2 rows show the left panel
    assert out.getpixel((0, 128)) == (30, 0, 0)     # port 3 rows show the right panel


def test_retile_rejects_bad_port_order():
    with pytest.raises(ValueError):
        retile_for_parallel(_two_color_frame(3), port_panels=[1, 1, 3])


def test_port_for_panel():
    from flightwall.display.matrix import port_for_panel
    assert [port_for_panel(p, [2, 1, 3]) for p in (1, 2, 3)] == [2, 1, 3]


def test_config_loads_example_port_order(tmp_path):
    from flightwall.config import REPO, load_config
    cfg = load_config(REPO / "config" / "flightwall.example.toml")
    assert cfg.matrix.parallel == 3 and cfg.matrix.port_panels == (2, 1, 3)
    assert cfg.matrix.gpio_slowdown == 4
    bad = tmp_path / "bad.toml"
    bad.write_text("[matrix]\nparallel = 3\nport_panels = [1, 2]\n")
    with pytest.raises(ValueError):
        load_config(bad)


def test_panel_test_runs_with_fake_matrix(monkeypatch, capsys):
    """Exercise the on-Pi test command end to end with a stand-in for the rgbmatrix module."""
    import sys
    import types

    shown = []

    class FakeCanvas:
        def SetImage(self, img):
            shown.append(img.copy())

    class FakeMatrix:
        def __init__(self, options):
            self.options = options
            self.brightness = options.brightness

        def CreateFrameCanvas(self):
            return FakeCanvas()

        def SwapOnVSync(self, c):
            return c

        def Clear(self):
            pass

    class FakeOptions:
        pass

    monkeypatch.setitem(sys.modules, "rgbmatrix", types.SimpleNamespace(RGBMatrix=FakeMatrix, RGBMatrixOptions=FakeOptions))
    from flightwall.display import panel_test

    panel_test.main(["ids", "--seconds", "0.2"])
    assert shown and shown[-1].size == (64, 192)
    panel_test.main(["frame", "--seconds", "0.2", "--sample", "united_climb"])
    assert shown[-1].size == (64, 192)
    out = capsys.readouterr().out
    assert "port_panels=[2, 1, 3]" in out
