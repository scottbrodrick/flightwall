"""Alternative layouts B-D for comparison mockups (not used by the app until Scott picks one).

Option A is the app's standard layout (flightwall.render.layouts.render_standard).
All options follow the same rules: native resolution, bitmap fonts, unknown data shown as "--".
"""
from __future__ import annotations

from PIL import Image

from flightwall.logos import get_logo
from flightwall.models import DisplayState
from flightwall.render import icons
from flightwall.render.bdf import load_font as F
from flightwall.render.layouts import UNKNOWN, _PHASE_STYLE, _fit, aircraft_label, operator_label, stats_fields
from flightwall.render.theme import get_theme

T = get_theme("airport_board")
LABEL = (110, 110, 110)


def _center(font, text, x0, w):
    return x0 + (w - font.text_width(text)) // 2


def _hrule(img, y, x0=0, x1=None):
    for x in range(x0, x1 if x1 is not None else img.width):
        img.putpixel((x, y), T.rule)


def _logo(img, s: DisplayState, xy, size):
    if s.airline and (s.airline.icao or s.airline.iata):
        img.paste(get_logo(s.airline.icao, size, s.airline.iata or s.airline.icao), xy)
        return
    px = img.load()
    x0, y0 = xy
    for y in range(size):
        for x in range(size):
            if not (x in (0, size - 1) and y in (0, size - 1)):
                px[x0 + x, y0 + y] = (30, 30, 34)
    icon = icons.PLANE_BIG if size >= 24 else icons.PLANE_RIGHT
    w, h = icons.size(icon)
    icons.draw_icon(img, (x0 + (size - w) // 2, y0 + (size - h) // 2), icon, T.secondary)


def _status(img, s, right, y, font="5x7"):
    st = _PHASE_STYLE.get(s.phase)
    if not st:
        return
    icon, word = st
    f = F(font)
    x = right - f.text_width(word)
    f.draw(img, (x, y), word, T.status)
    if icon:
        w, _ = icons.size(icon)
        icons.draw_icon(img, (x - w - 2, y + 1), icon, T.status)


def _route_parts(s):
    r = s.route
    return (r.origin if r else None), (r.destination if r else None)


def _has_route(s):
    o, d = _route_parts(s)
    return bool((o and o.iata) or (d and d.iata))


def _stats_row(img, s, y, x0, w, font="5x7"):
    f = F(font)
    fs = stats_fields(s)
    txt = [t or UNKNOWN for t in fs]
    col = [T.stats if t else T.unknown for t in fs]
    ws = [f.text_width(t) for t in txt]
    gap = (w - sum(ws)) / 3
    x = x0
    for i, (t, c, ww) in enumerate(zip(txt, col, ws)):
        f.draw(img, (x0 + w - ww if i == 3 else int(round(x)), y), t, c)
        x += ww + gap


def _route_header(img, s, top, x0, w):
    """Big amber codes at both ends, dotted track with plane, cities underneath."""
    big, sm = F("7x13B"), F("5x7")
    o, d = _route_parts(s)
    if not _has_route(s):
        msg = "ROUTE NOT AVAILABLE"
        sm.draw(img, (_center(sm, msg, x0, w), top + 5), msg, T.unknown)
        return
    L = o.iata if o and o.iata else UNKNOWN
    R = d.iata if d and d.iata else UNKNOWN
    lw = big.draw(img, (x0, top - 2), L, T.airport if L != UNKNOWN else T.unknown)
    rw = big.text_width(R)
    big.draw(img, (x0 + w - rw, top - 2), R, T.airport if R != UNKNOWN else T.unknown)
    pw, ph = icons.size(icons.PLANE_RIGHT)
    a, b = x0 + lw + 4, x0 + w - rw - 5
    my = top + 4
    pxp = (a + b - pw) // 2
    for x in range(a, b + 1, 2):
        if not pxp - 2 <= x <= pxp + pw + 1:
            img.putpixel((x, my), T.rule if x < pxp else T.secondary)
    icons.draw_icon(img, (pxp, my - 3), icons.PLANE_RIGHT, T.icon)
    half = w // 2 - 3
    if o and o.city:
        f, t = _fit(o.city, ["5x7", "4x6"], half)
        f.draw(img, (x0, top + 12), t, T.secondary)
    if d and d.city:
        f, t = _fit(d.city, ["5x7", "4x6"], half)
        f.draw(img, (x0 + w - f.text_width(t), top + 12), t, T.secondary)


# ---------------------------------------------------------------- B: route first
def layout_route_first(s: DisplayState, width=192, height=64) -> Image.Image:
    img = Image.new("RGB", (width, height))
    _route_header(img, s, 1, 0, width)
    _hrule(img, 21)
    _logo(img, s, (0, 24), 24)
    ident = s.ident
    f, t = _fit(ident or UNKNOWN, ["7x13B", "6x10"], 90)
    f.draw(img, (28, 23), t, T.primary if ident else T.unknown)
    _status(img, s, width - 1, 24)
    op, ac = operator_label(s), aircraft_label(s)
    line = " / ".join(x for x in (op, ac) if x) or UNKNOWN
    f, t = _fit(line, ["5x7", "4x6"], width - 28)
    f.draw(img, (28, 37), t, T.secondary if (op or ac) else T.unknown)
    _hrule(img, 50)
    _stats_row(img, s, 54, 0, width)
    return img


# ---------------------------------------------------------------- C: one panel per topic
def layout_three_panels(s: DisplayState, width=192, height=64) -> Image.Image:
    """Panel 1 = who (logo, flight, airline, type); panel 2 = where (route); panel 3 = how (stats)."""
    img = Image.new("RGB", (width, height))
    big, mid, sm = F("7x13B"), F("5x7"), F("4x6")
    # panel 1
    _logo(img, s, (16, 0), 32)
    ident = s.ident
    f, t = _fit(ident or UNKNOWN, ["7x13B", "6x13B", "6x10", "5x7"], 64)
    f.draw(img, (_center(f, t, 0, 64), 33), t, T.primary if ident else T.unknown)
    op, ac = operator_label(s), aircraft_label(s)
    if op:
        f, t = _fit(op, ["4x6"], 63)
        f.draw(img, (_center(f, t, 0, 63), 48), t, T.secondary)
    f, t = _fit(ac or UNKNOWN, ["4x6"], 63)
    f.draw(img, (_center(f, t, 0, 63), 56), t, T.primary if ac else T.unknown)
    # panel 2
    X = 64
    o, d = _route_parts(s)
    if _has_route(s):
        for ap, y in ((o, -1), (d, 33)):
            code = ap.iata if ap and ap.iata else UNKNOWN
            big.draw(img, (_center(big, code, X, 64), y), code, T.airport if code != UNKNOWN else T.unknown)
            if ap and ap.city:
                f, t = _fit(ap.city, ["5x7", "4x6"], 62)
                f.draw(img, (_center(f, t, X, 64), y + 13), t, T.secondary)
        dn = icons.PLANE_DOWN
        w, h = icons.size(dn)
        icons.draw_icon(img, (X + (64 - w) // 2, 22), dn, T.icon)
    else:
        for i, word in enumerate(["ROUTE", "NOT", "AVAILABLE"]):
            sm.draw(img, (_center(sm, word, X, 64), 18 + i * 9), word, T.unknown)
    # panel 3
    X = 128
    fs = stats_fields(s)
    labels = ["ALT", "SPD", "HDG", "DIST"]
    for i, (lab, val) in enumerate(zip(labels, fs)):
        y = 1 + i * 12
        F("tom-thumb").draw(img, (X + 2, y + 2), lab, LABEL)
        v = val or UNKNOWN
        mid.draw(img, (width - 1 - mid.text_width(v), y), v, T.stats if val else T.unknown)
    st = _PHASE_STYLE.get(s.phase)
    if st:
        icon, word = st
        tw = mid.text_width(word) + (7 if icon else 0)
        x = X + (64 - tw) // 2
        if icon:
            icons.draw_icon(img, (x, 56), icon, T.status)
            x += 7
        mid.draw(img, (x, 55), word, T.status)
    return img


# ---------------------------------------------------------------- D: departure board
def layout_board(s: DisplayState, width=192, height=64) -> Image.Image:
    img = Image.new("RGB", (width, height))
    lab, val = F("tom-thumb"), F("5x7")
    VX = 19
    colw = 126 - VX

    def row(i, label, parts, x0=0, vx=VX):
        y = i * 9 + 1
        lab.draw(img, (x0, y + 1), label, LABEL)
        x = x0 + vx
        for text, color in parts:
            if text:
                x += val.draw(img, (x, y), text, color) + 5

    def ap(a):
        if a and a.iata:
            city = _fit(a.city, ["5x7"], colw - 20)[1] if a.city else None
            return [(a.iata, T.airport), (city, T.secondary)]
        return [(UNKNOWN, T.unknown)]

    o, d = _route_parts(s)
    op, ac = operator_label(s), aircraft_label(s)
    row(0, "FLT", [(s.ident or UNKNOWN, T.primary if s.ident else T.unknown)])
    row(1, "OPR", [(_fit(op, ["5x7"], colw)[1] if op else UNKNOWN, T.secondary if op else T.unknown)])
    row(2, "FROM", ap(o))
    row(3, "TO", ap(d))
    row(4, "TYPE", [(_fit(ac, ["5x7"], colw)[1] if ac else UNKNOWN, T.primary if ac else T.unknown)])
    fs = stats_fields(s)

    def st(v):
        return (v or UNKNOWN, T.stats if v else T.unknown)

    row(5, "ALT", [st(fs[0])])
    row(5, "SPD", [st(fs[1])], x0=96, vx=19)
    row(6, "HDG", [st(fs[2])])
    row(6, "DIST", [st(fs[3])], x0=96, vx=19)
    # right panel: logo + status
    _logo(img, s, (144, 1), 32)
    _status(img, s, 191, 37)
    _hrule(img, 45, 0, 192)
    return img
