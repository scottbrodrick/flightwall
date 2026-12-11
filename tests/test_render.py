"""Rendering tests: frame geometry, data-honesty rules, golden images for every sample."""
import os
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from flightwall.models import Aircraft, AircraftInfo, Airline, DisplayState, FlightPhase
from flightwall.render import canvas_size, render_frame
from flightwall.render.bdf import load_font
from flightwall.render.layouts import aircraft_label, operator_label, stats_fields
from flightwall.sim.samples import load_samples

GOLDEN = Path(__file__).parent / "fixtures" / "golden"
UPDATE = os.environ.get("FLIGHTWALL_UPDATE_GOLDEN") == "1"
SAMPLES = load_samples()
IDLE_TIME = datetime(2026, 12, 9, 21, 7)


def _frames():
    yield from SAMPLES.items()
    yield "idle_clock", None


@pytest.mark.parametrize("panels", [1, 2, 3])
def test_canvas_size_follows_panel_count(panels):
    assert canvas_size(panels) == (64 * panels, 64)


@pytest.mark.parametrize("sid,state", list(_frames()))
def test_frame_is_native_rgb(sid, state):
    img = render_frame(state, now=IDLE_TIME)
    assert img.size == (192, 64) and img.mode == "RGB"


def test_two_panel_layout_still_renders():
    img = render_frame(SAMPLES["united_climb"], panels=2)
    assert img.size == (128, 64)


@pytest.mark.parametrize("sid,state", list(_frames()))
def test_golden_image(sid, state):
    """Pixel-exact regression check. After an intended layout change run:
    FLIGHTWALL_UPDATE_GOLDEN=1 pytest tests/test_render.py   and review the PNGs in git diff."""
    img = render_frame(state, now=IDLE_TIME)
    path = GOLDEN / f"{sid}.png"
    if UPDATE or not path.exists():
        GOLDEN.mkdir(parents=True, exist_ok=True)
        img.save(path)
        if not UPDATE:
            pytest.skip(f"golden image created: {path.name}")
    expected = Image.open(path).convert("RGB")
    assert ImageChops.difference(img, expected).getbbox() is None, f"{sid} differs from golden image"


def test_ident_converts_icao_callsign_to_iata_flight_number():
    s = SAMPLES["united_climb"]
    assert s.ident == "UA1544"


def test_ident_falls_back_to_callsign_then_registration():
    a = Aircraft(hex="abc123", lat=41.7, lon=-88.1, callsign="REACH342")
    assert DisplayState(aircraft=a).ident == "REACH342"
    b = Aircraft(hex="abc123", lat=41.7, lon=-88.1, registration="N123AB")
    assert DisplayState(aircraft=b).ident == "N123AB"
    c = Aircraft(hex="abc123", lat=41.7, lon=-88.1)
    assert DisplayState(aircraft=c).ident is None


def test_unknown_fields_stay_unknown():
    """Never fabricate: missing data must come out as None, not a guess."""
    s = SAMPLES["bare_minimum"]
    assert stats_fields(s)[:3] == [None, None, None]
    assert aircraft_label(s) is None
    assert s.route is None and s.airline is None
    assert s.phase is FlightPhase.UNKNOWN
    assert operator_label(s) == "ICAO A77777"   # the transponder address is real data


def test_military_label_only_when_flagged():
    a = Aircraft(hex="ae0001", lat=41.7, lon=-88.1, callsign="RCH1")
    assert operator_label(DisplayState(aircraft=a)) is None
    m = Aircraft(hex="ae0001", lat=41.7, lon=-88.1, callsign="RCH1", military=True)
    assert operator_label(DisplayState(aircraft=m)) == "Military"


def test_stats_formatting():
    s = SAMPLES["united_climb"]
    alt, spd, hdg, dist = stats_fields(s)
    assert alt == "12,350ft" and spd == "285kt" and hdg == "SW 224\xb0"
    assert dist.endswith("mi")


def test_aircraft_label_prefers_manufacturer_and_model():
    a = Aircraft(hex="a", lat=0, lon=0, type_code="B738")
    assert aircraft_label(DisplayState(aircraft=a)) == "B738"
    assert aircraft_label(DisplayState(aircraft=a, info=AircraftInfo(manufacturer="Boeing", model="737-800"))) == "Boeing 737-800"


def test_long_text_never_overflows_canvas():
    a = Aircraft(hex="a", lat=0, lon=0, callsign="ABCDEFGHIJKLMNOP")
    s = DisplayState(aircraft=a, airline=Airline(name="An Extremely Long Airline Name International"),
                     info=AircraftInfo(manufacturer="Bombardier", model="CRJ-900LR NextGen Extended"))
    img = render_frame(s)
    assert img.size == (192, 64)  # drawing is clipped; fit() truncates with a dot


def test_fonts_have_degree_sign():
    assert load_font("4x6").glyph("\xb0") is not load_font("4x6").fallback


def test_layout_options_render_for_mockups():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "mockups"))
    from layout_options import layout_board, layout_route_first, layout_three_panels

    for fn in (layout_route_first, layout_three_panels, layout_board):
        for state in SAMPLES.values():
            assert fn(state).size == (192, 64)


def test_logo_lookup_from_callsign_prefix():
    from flightwall.logos import airline_code_for, get_logo, has_logo

    assert airline_code_for(None, "SWA2817") == "SWA"
    assert airline_code_for(None, "N172SP") is None          # registration, not an airline
    assert airline_code_for(None, "REACH342") is None        # military callsign
    assert airline_code_for("ual", "SKW5501") == "UAL"       # metadata wins
    assert has_logo("UAL") and has_logo("FDX")               # converted and hand-made
    assert get_logo("UAL", 32).size == (32, 32)


def test_callsign_only_flight_gets_logo():
    a = Aircraft(hex="abc", lat=41.75, lon=-88.15, callsign="SKW5501")
    img = render_frame(DisplayState(aircraft=a))
    from flightwall.logos import get_logo
    assert img.crop((0, 0, 32, 32)).tobytes() == get_logo("SKW", 32).tobytes()


def test_every_shipped_logo_is_32px_rgb():
    from flightwall.logos import logo_index
    from flightwall.render.bdf import assets_dir

    idx = logo_index()
    assert len(idx) > 150
    for code in idx:
        im = Image.open(assets_dir() / "logos" / f"{code}.png")
        assert im.size == (32, 32) and im.mode == "RGB", code
