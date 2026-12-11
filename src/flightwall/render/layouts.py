"""Layouts: pure functions from data to a native-resolution Pillow image.

The same image goes to the physical matrix (display.matrix) and to the simulator
(display.simulator), so what you see in the simulator is exactly what the panels get (D-015).

Rules (spec §4–5, D-010, D-014):
* draw at native resolution with bitmap fonts and pixel-art icons; nothing is scaled down;
* never invent data: a ``None`` field is omitted or drawn as ``--`` in the "unknown" color.
"""
from __future__ import annotations

from datetime import datetime

from PIL import Image

from ..geo import compass_point
from ..logos import airline_code_for, get_logo, has_logo
from ..models import DisplayState, FlightPhase
from . import icons
from .bdf import BdfFont, load_font
from .theme import Color, Theme

UNKNOWN = "--"
LOGO_SIZE = 32


def _fit(text: str, fonts: list[str], max_w: int) -> tuple[BdfFont, str]:
    """First font in ``fonts`` that fits ``text`` in ``max_w`` px; else truncate in the last one."""
    for name in fonts:
        f = load_font(name)
        if f.text_width(text) <= max_w:
            return f, text
    f = load_font(fonts[-1])
    while text and f.text_width(text + ".") > max_w:
        text = text[:-1]
    return f, text.rstrip() + "."


def _fmt_int(n: float) -> str:
    return f"{int(round(n)):,}"


def stats_fields(state: DisplayState) -> list[str | None]:
    """Altitude, ground speed, heading, distance as display strings (None = unknown)."""
    a = state.aircraft
    if a.on_ground:
        alt = "GND"
    elif a.altitude_ft is not None:
        alt = f"{_fmt_int(a.altitude_ft)}ft"
    else:
        alt = None
    spd = f"{int(round(a.ground_speed_kt))}kt" if a.ground_speed_kt is not None else None
    hdg = f"{compass_point(a.track_deg)} {int(round(a.track_deg)) % 360:03d}\xb0" if a.track_deg is not None else None
    dist = f"{state.distance_mi:.1f}mi" if state.distance_mi is not None else None
    return [alt, spd, hdg, dist]


def aircraft_label(state: DisplayState) -> str | None:
    info = state.info
    if info.manufacturer and info.model:
        return f"{info.manufacturer} {info.model}"
    return info.model or state.aircraft.type_code


def operator_label(state: DisplayState) -> str | None:
    if state.airline and state.airline.name:
        return state.airline.name
    if state.info.owner:
        return state.info.owner
    reg = state.registration
    if reg and reg != state.ident:
        return reg
    if state.aircraft.military:
        return "Military"           # only when the provider flags it (dbFlags), never guessed
    if state.ident is None:
        return f"ICAO {state.aircraft.hex.upper()}"   # transponder address is still real data
    return None


_PHASE_STYLE = {
    FlightPhase.CLIMBING: (icons.ARROW_UP, "CLIMB"),
    FlightPhase.DESCENDING: (icons.ARROW_DOWN, "DESCEND"),
    FlightPhase.CRUISING: (icons.LEVEL, "CRUISE"),
    FlightPhase.LEVEL: (icons.LEVEL, "LEVEL"),
    FlightPhase.ON_GROUND: (None, "GROUND"),
}


def render_standard(state: DisplayState, theme: Theme, width: int = 192, height: int = 64) -> Image.Image:
    img = Image.new("RGB", (width, height), theme.background)
    small, mid = load_font("4x6"), load_font("5x7")

    # --- Logo (top-left 32×32) ---------------------------------------------------------------
    code = airline_code_for(state.airline.icao if state.airline else None, state.aircraft.callsign)
    if has_logo(code):
        logo = get_logo(code, LOGO_SIZE)
    elif state.airline and (state.airline.icao or state.airline.iata):
        logo = get_logo(state.airline.icao, LOGO_SIZE, state.airline.iata or state.airline.icao)
    else:
        logo = None
    if logo is not None:
        img.paste(logo, (0, 0))
    else:
        _generic_badge(img, theme)

    tx = LOGO_SIZE + 4
    text_w = width - tx

    # --- Status (top-right, green) ---------------------------------------------------------
    status_w = 0
    style = _PHASE_STYLE.get(state.phase)
    if style:
        icon, word = style
        sfont = mid if width >= 192 else small
        status_w = sfont.text_width(word)
        sx = width - status_w
        sfont.draw(img, (sx, 1), word, theme.status)
        if icon:
            iw, _ = icons.size(icon)
            icons.draw_icon(img, (sx - iw - 2, 2 if sfont is mid else 1), icon, theme.status)
            status_w += iw + 2
        status_w += 3

    # --- Line 1: flight number / callsign / registration --------------------------------------
    ident = state.ident
    if ident:
        f, t = _fit(ident, ["7x13B", "6x13B", "6x10"], text_w)
        f.draw(img, (tx, -1), t, theme.primary)
    else:
        load_font("7x13B").draw(img, (tx, -1), UNKNOWN, theme.unknown)

    # --- Line 2: airline / operator -----------------------------------------------------------
    op = operator_label(state)
    if op:
        f, t = _fit(op, ["5x7", "4x6"], text_w)
        f.draw(img, (tx, 13), t, theme.secondary)

    # --- Line 3: aircraft manufacturer + model -------------------------------------------------
    ac = aircraft_label(state)
    if ac:
        f, t = _fit(ac, ["5x7", "4x6"], text_w)
        f.draw(img, (tx, 23), t, theme.primary)
    else:
        mid.draw(img, (tx, 23), UNKNOWN, theme.unknown)

    # --- Route row --------------------------------------------------------------------------
    # --- Divider between the flight block and the route (Scott, 2026-12-11) -------------------
    px = img.load()
    for x in range(width):
        px[x, 33] = theme.rule

    _draw_route(img, state, theme, top=35)

    # --- Stats line (light blue) -------------------------------------------------------------
    _draw_stats(img, state, theme, y=height - 6)
    return img


def _generic_badge(img: Image.Image, theme: Theme) -> None:
    """Neutral badge for aircraft without a known airline: dark tile with a plane outline."""
    s = LOGO_SIZE
    px = img.load()
    for y in range(s):
        for x in range(s):
            if 2 <= x < s - 2 and 2 <= y < s - 2 or (0 < x < s - 1 and 2 <= y < s - 2) or (2 <= x < s - 2 and 0 < y < s - 1):
                px[x, y] = (30, 30, 34)
    w, h = icons.size(icons.PLANE_BIG)
    icons.draw_icon(img, ((s - w) // 2, (s - h) // 2), icons.PLANE_BIG, theme.secondary)


def _draw_route(img: Image.Image, state: DisplayState, theme: Theme, top: int) -> None:
    width = img.width
    big, small = load_font("7x13B"), load_font("4x6")
    route = state.route
    o = route.origin if route else None
    d = route.destination if route else None
    pw, ph = icons.size(icons.PLANE_RIGHT)
    cap = 9  # cap height of 7x13B
    code_top = top - (big.ascent - cap)

    if not (o and o.iata) and not (d and d.iata):
        # No route known: say so plainly instead of leaving a hole or guessing.
        msg = "ROUTE NOT AVAILABLE"
        small.draw(img, ((width - small.text_width(msg)) // 2, top + 2), msg, theme.unknown)
        return

    left = o.iata if o and o.iata else UNKNOWN
    right = d.iata if d and d.iata else UNKNOWN
    lw = big.draw(img, (0, code_top), left, theme.airport if left != UNKNOWN else theme.unknown)
    rw = big.text_width(right)
    big.draw(img, (width - rw, code_top), right, theme.airport if right != UNKNOWN else theme.unknown)

    # dotted track between the codes with the plane in the middle
    x0, x1 = lw + 3, width - rw - 4
    mid_y = top + cap // 2
    px = img.load()
    plane_x = (x0 + x1 - pw) // 2 + 1
    for x in range(x0, x1 + 1, 2):
        if not plane_x - 2 <= x <= plane_x + pw + 1:
            px[x, mid_y] = theme.rule if x < plane_x else theme.secondary
    icons.draw_icon(img, (plane_x, mid_y - ph // 2), icons.PLANE_RIGHT, theme.icon)

    # cities under the codes; each gets half the width
    half = width // 2 - 2
    cy = top + cap + 3
    if o and o.city:
        f, t = _fit(o.city, ["4x6"], half)
        f.draw(img, (0, cy), t, theme.secondary)
    if d and d.city:
        f, t = _fit(d.city, ["4x6"], half)
        f.draw(img, (width - f.text_width(t), cy), t, theme.secondary)


def _draw_stats(img: Image.Image, state: DisplayState, theme: Theme, y: int) -> None:
    fields = stats_fields(state)
    texts = [t if t is not None else UNKNOWN for t in fields]
    colors = [theme.stats if t is not None else theme.unknown for t in fields]
    # 5x7 when the canvas is wide enough (three panels), otherwise the compact 4x6.
    font = load_font("5x7")
    if sum(font.text_width(t) for t in texts) + 3 * 12 > img.width:
        font = load_font("4x6")
    y -= font.height - 6          # keep the bottom row on the last line of LEDs
    widths = [font.text_width(t) for t in texts]
    gap = (img.width - sum(widths)) / (len(texts) - 1)
    # thin rule above the stats
    px = img.load()
    for x in range(img.width):
        px[x, y - 3] = theme.rule
    x = 0.0
    for i, (t, c, w) in enumerate(zip(texts, colors, widths)):
        xi = img.width - w if i == len(texts) - 1 else int(round(x))
        font.draw(img, (xi, y), t, c)
        x += w + gap


def render_idle(now: datetime, theme: Theme, radius_mi: float, width: int = 192, height: int = 64,
                message: str | None = None) -> Image.Image:
    """Clock shown when no aircraft is within range."""
    img = Image.new("RGB", (width, height), theme.background)
    big, small = load_font("7x13B"), load_font("4x6")
    hhmm = now.strftime("%I:%M").lstrip("0")
    ampm = now.strftime("%p")
    tw = big.text_width(hhmm) + 2 + small.text_width(ampm)
    x = (width - tw) // 2
    x += big.draw(img, (x, 12), hhmm, theme.primary) + 2
    small.draw(img, (x, 12 + big.ascent - 9), ampm, theme.secondary)
    date = now.strftime("%a %b %d").upper()
    small.draw(img, ((width - small.text_width(date)) // 2, 29), date, theme.secondary)
    msg = message or f"NO AIRCRAFT WITHIN {radius_mi:g} MI"
    f, t = _fit(msg, ["4x6"], width)
    f.draw(img, ((width - f.text_width(t)) // 2, height - 10), t, theme.status)
    return img
