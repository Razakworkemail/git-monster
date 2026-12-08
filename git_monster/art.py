"""Draws the monster as SVG. Original art, built from simple shapes.

Two public functions:
  monster_svg(state)  - just the creature on a 200x200 canvas
  card_svg(state)     - a 540x300 status card (creature + stat bars) for your README

The art is a pure function of the state, so the same state always draws the same
picture. The seed only nudges the colour hue a little so every user's monster
looks a bit different.
"""
import colorsys
from html import escape

from . import config as C
from .forms import FORMS
from .rules import form_of, mood, seeded_rng, stage_report

GROUND_Y = 165      # the monster stands on this line (canvas is 200x200)
CX = 100            # horizontal centre


# ---- colour helpers ---------------------------------------------------------
def _hex_to_hls(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return colorsys.rgb_to_hls(r, g, b)


def _hls_to_hex(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0, min(1, l)), max(0, min(1, s)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def palette(base, seed):
    """Return (main, dark, light) colours; the seed rotates the hue by up to +-25 degrees."""
    shift = (seeded_rng(seed, "hue").random() - 0.5) * 50 / 360
    h, l, s = _hex_to_hls(base)
    return (_hls_to_hex(h + shift, l, s),
            _hls_to_hex(h + shift, l * 0.72, s),
            _hls_to_hex(h + shift, min(0.93, l + (1 - l) * 0.55), s))


# ---- individual body parts (each returns an SVG string) ----------------------
def _ears(kind, w, h, main, dark):
    top = GROUND_Y - 2 * h
    out = ""
    for sx in (-1, 1):
        x = CX + sx * w * 0.62
        if kind == "round":
            out += f'<circle cx="{x}" cy="{top + 8}" r="{w * 0.24}" fill="{main}"/>'
            out += f'<circle cx="{x}" cy="{top + 8}" r="{w * 0.13}" fill="{dark}" opacity=".5"/>'
        elif kind == "pointy":
            out += (f'<path d="M{x - sx * 14},{top + 18} L{x + sx * 8},{top - 20} L{x + sx * 14},{top + 22} Z" '
                    f'fill="{main}" stroke="{dark}" stroke-width="2" stroke-linejoin="round"/>')
        elif kind == "long":
            out += (f'<ellipse cx="{x}" cy="{top - 8}" rx="{w * 0.14}" ry="{h * 0.55}" fill="{main}" '
                    f'transform="rotate({sx * 18} {x} {top + 10})"/>')
            out += (f'<ellipse cx="{x}" cy="{top - 6}" rx="{w * 0.07}" ry="{h * 0.38}" fill="{dark}" opacity=".45" '
                    f'transform="rotate({sx * 18} {x} {top + 10})"/>')
    return out


def _horns(kind, w, h, accent):
    top = GROUND_Y - 2 * h
    out = ""
    for sx in (-1, 1):
        x = CX + sx * w * 0.42
        if kind == "small":
            out += f'<path d="M{x - 7},{top + 8} L{x + sx * 4},{top - 12} L{x + 7},{top + 8} Z" fill="{accent}"/>'
        elif kind == "big":
            out += (f'<path d="M{x - 10},{top + 10} L{x + sx * 10},{top - 34} L{x + 10},{top + 10} Z" '
                    f'fill="{accent}" stroke="#2b2438" stroke-width="1.5" stroke-linejoin="round"/>')
        elif kind == "curl":
            out += (f'<path d="M{x - 6},{top + 10} C{x - sx * 4},{top - 22} {x + sx * 22},{top - 24} {x + sx * 24},{top - 4} '
                    f'C{x + sx * 18},{top - 12} {x + sx * 10},{top - 8} {x + 7},{top + 10} Z" fill="{accent}"/>')
    return out


def _wings(kind, w, h, main, dark, light):
    cy = GROUND_Y - h - h * 0.2
    out = ""
    for sx in (-1, 1):
        x = CX + sx * w * 0.9
        if kind == "fairy":
            s = 1.0 if w < 46 else 0.95
            out += (f'<ellipse cx="{x + sx * 22 * s}" cy="{cy - 14 * s}" rx="{22 * s}" ry="{34 * s}" fill="{light}" opacity=".75" '
                    f'stroke="{main}" stroke-width="2" transform="rotate({sx * 28} {x} {cy})" class="flap"/>')
            out += (f'<ellipse cx="{x + sx * 16 * s}" cy="{cy + 16 * s}" rx="{14 * s}" ry="{20 * s}" fill="{light}" opacity=".6" '
                    f'stroke="{main}" stroke-width="2" transform="rotate({-sx * 20} {x} {cy})"/>')
        elif kind == "bat":
            k = 1.0 if w < 50 else 1.05
            out += (f'<path d="M{x},{cy + 8} C{x + sx * 20 * k},{cy - 40 * k} {x + sx * 50 * k},{cy - 34 * k} {x + sx * 62 * k},{cy - 44 * k} '
                    f'Q{x + sx * 52 * k},{cy - 20 * k} {x + sx * 52 * k},{cy - 6 * k} Q{x + sx * 40 * k},{cy - 14 * k} {x + sx * 34 * k},{cy + 4 * k} '
                    f'Q{x + sx * 22 * k},{cy - 6 * k} {x},{cy + 24} Z" fill="{dark}" stroke="#2b2438" stroke-width="1.5" stroke-linejoin="round" class="flap"/>')
        elif kind == "small":
            out += (f'<ellipse cx="{x + sx * 10}" cy="{cy - 6}" rx="10" ry="18" fill="{dark}" '
                    f'transform="rotate({sx * 30} {x} {cy})"/>')
    return out


def _tail(kind, w, h, main, accent):
    x0, y0 = CX + w * 0.8, GROUND_Y - h * 0.5
    if kind == "curl":
        return (f'<path d="M{x0 - 4},{y0 + 4} C{x0 + 26},{y0 + 8} {x0 + 40},{y0 - 20} {x0 + 26},{y0 - 28} C{x0 + 18},{y0 - 32} {x0 + 12},{y0 - 24} {x0 + 19},{y0 - 20}" fill="none" '
                f'stroke="{main}" stroke-width="7" stroke-linecap="round" class="wag"/>')
    if kind == "spade":
        return (f'<g class="wag"><path d="M{x0 - 4},{y0} C{x0 + 20},{y0 + 8} {x0 + 30},{y0 - 6} {x0 + 36},{y0 - 20}" fill="none" '
                f'stroke="{main}" stroke-width="6" stroke-linecap="round"/>'
                f'<path d="M{x0 + 28},{y0 - 12} L{x0 + 36},{y0 - 34} L{x0 + 46},{y0 - 14} Z" fill="{accent}"/></g>')
    if kind == "long":
        return (f'<path d="M{x0 - 6},{y0 + 8} C{x0 + 18},{y0 + 22} {x0 + 26},{y0 - 6} {x0 + 44},{y0 + 4} '
                f'S{x0 + 56},{y0 + 22} {x0 + 70},{y0 + 8}" fill="none" stroke="{main}" stroke-width="8" '
                f'stroke-linecap="round" class="wag"/>')
    return ""


def _spikes(w, h, accent):
    """A row of triangles across the top of the head."""
    out = ""
    top = GROUND_Y - 2 * h
    for i in range(-2, 3):
        x = CX + i * w * 0.26
        y = top + 4 + abs(i) * h * 0.1
        out += f'<path d="M{x - 7},{y + 4} L{x},{y - 14} L{x + 7},{y + 4} Z" fill="{accent}"/>'
    return out


def _halo(w, h):
    top = GROUND_Y - 2 * h
    return (f'<ellipse cx="{CX}" cy="{top - 16}" rx="{w * 0.42}" ry="7" fill="none" stroke="#ffe27a" '
            f'stroke-width="4" class="bob"/>')


def _spots(w, h, dark, stripes=False):
    cy = GROUND_Y - h
    if stripes:
        return "".join(
            f'<path d="M{CX + dx - 8},{cy - h * 0.7} q8,{h * 0.35} 0,{h * 0.7}" stroke="{dark}" stroke-width="5" '
            f'fill="none" stroke-linecap="round" opacity=".55"/>' for dx in (-w * 0.6, -w * 0.3, w * 0.3, w * 0.6))
    pts = [(-0.55, -0.25, 7), (0.5, -0.5, 6), (-0.2, 0.45, 5), (0.58, 0.2, 6), (-0.62, 0.3, 4)]
    return "".join(f'<circle cx="{CX + px * w}" cy="{cy + py * h}" r="{r}" fill="{dark}" opacity=".45"/>'
                   for px, py, r in pts)


def _face(w, h, md, dark):
    """Eyes and mouth. They change with mood: happy, ok, sad and/or hungry."""
    cy = GROUND_Y - h
    fy = cy - h * 0.2                      # eye line
    ex = w * 0.38                          # eye spacing
    r = max(4.5, w * 0.12)
    out = '<g class="blink">'
    for sx in (-1, 1):
        x = CX + sx * ex
        if md["happy"] and not md["hungry"]:                 # ^ ^  happy arcs
            out += (f'<path d="M{x - r},{fy + 2} Q{x},{fy - r * 1.5} {x + r},{fy + 2}" fill="none" '
                    f'stroke="#2b2438" stroke-width="3.2" stroke-linecap="round"/>')
        else:                                                 # round eyes with a glint
            out += f'<circle cx="{x}" cy="{fy}" r="{r}" fill="#2b2438"/>'
            out += f'<circle cx="{x - r * 0.3}" cy="{fy - r * 0.35}" r="{r * 0.35}" fill="#fff"/>'
        if md["sad"]:                                         # droopy brows + a tear
            out += (f'<path d="M{x - r - 2},{fy - r - 2 + (0 if sx > 0 else 4)} L{x + r + 2},{fy - r - 2 + (4 if sx > 0 else 0)}" '
                    f'stroke="#2b2438" stroke-width="2.5" stroke-linecap="round"/>')
            if sx > 0:
                out += f'<path d="M{x + 2},{fy + r + 2} q-4,8 0,10 q4,-2 0,-10" fill="#7fc8ff"/>'
    out += "</g>"
    my = fy + h * 0.42
    if md["hungry"]:                                          # mouth wide open: "feed me"
        out += (f'<ellipse cx="{CX}" cy="{my}" rx="{w * 0.17}" ry="{h * 0.17}" fill="#2b2438"/>'
                f'<ellipse cx="{CX}" cy="{my + h * 0.1}" rx="{w * 0.1}" ry="{h * 0.06}" fill="#ff7b9c"/>')
    elif md["happy"]:                                         # big open smile
        out += (f'<path d="M{CX - w * 0.2},{my - 3} Q{CX},{my + h * 0.36} {CX + w * 0.2},{my - 3} Z" fill="#2b2438"/>'
                f'<path d="M{CX - w * 0.1},{my + h * 0.12} Q{CX},{my + h * 0.04} {CX + w * 0.1},{my + h * 0.12}" '
                f'fill="#ff7b9c" stroke="none"/>')
    elif md["sad"]:                                           # frown
        out += (f'<path d="M{CX - w * 0.14},{my + 5} Q{CX},{my - 6} {CX + w * 0.14},{my + 5}" fill="none" '
                f'stroke="#2b2438" stroke-width="3" stroke-linecap="round"/>')
    else:                                                     # small smile
        out += (f'<path d="M{CX - w * 0.13},{my - 1} Q{CX},{my + 9} {CX + w * 0.13},{my - 1}" fill="none" '
                f'stroke="#2b2438" stroke-width="3" stroke-linecap="round"/>')
    return out


def _mood_overlays(state, w, h, md):
    """Little extras that tell you what the monster needs at a glance."""
    out = ""
    top = GROUND_Y - 2 * h
    if md["dirty"]:
        for dx, dy in ((-0.5, 0.2), (0.3, -0.1), (0.1, 0.55), (-0.1, -0.5)):    # mud splotches
            out += (f'<ellipse cx="{CX + dx * w}" cy="{GROUND_Y - h + dy * h}" rx="7" ry="5" fill="#6b4a2b" opacity=".6"/>')
        for i, (fx, fy) in enumerate(((-w - 6, top + 14), (w + 6, top + 30), (-w + 6, top - 4))):  # buzzing flies
            out += (f'<g class="fly{i % 2}"><circle cx="{CX + fx}" cy="{fy}" r="2.6" fill="#222"/>'
                    f'<ellipse cx="{CX + fx - 3}" cy="{fy - 3}" rx="3" ry="1.6" fill="#fff" opacity=".8"/></g>')
        out += (f'<path d="M{CX + w * 0.2},{top - 6} q-6,-8 0,-16 q6,-8 0,-16" stroke="#8bc34a" stroke-width="2.5" '
                f'fill="none" stroke-linecap="round" opacity=".8"/>')
    if md["hungry"]:                                          # speech bubble
        out += ('<g class="bob"><rect x="120" y="6" width="74" height="26" rx="12" fill="#fff" stroke="#2b2438" stroke-width="2"/>'
                '<path d="M128,31 L124,42 L140,31 Z" fill="#fff" stroke="#2b2438" stroke-width="2" stroke-linejoin="round"/>'
                '<rect x="125" y="29" width="14" height="4" fill="#fff"/>'
                '<text x="157" y="24" font-size="13" font-weight="700" text-anchor="middle" fill="#2b2438" '
                'font-family="Verdana,Arial,sans-serif">feed me!</text></g>')
    if md["happy"] and not md["hungry"] and not md["dirty"]:  # floating hearts
        out += ('<path class="heart" d="M22,40 c-5,-8 -16,-1 -9,7 l9,8 l9,-8 c7,-8 -4,-15 -9,-7 Z" fill="#ff6b8b"/>'
                '<path class="heart2" d="M176,60 c-4,-6 -12,-1 -7,5 l7,6 l7,-6 c5,-6 -3,-11 -7,-5 Z" fill="#ff8fa8"/>')
    return out


def _egg(state, seed):
    main, dark, light = palette("#f2e6c9", seed)
    spot = palette("#7cc4a4", seed + "egg")[0]
    st = state["stats"]
    # little cracks appear when it is close to hatching
    need = C.GROWTH_AT[1]
    cracked = state["growth"] >= need * 0.6
    out = '<g class="wobble">'
    out += f'<path d="M{CX},{GROUND_Y - 100} C{CX + 52},{GROUND_Y - 100} {CX + 56},{GROUND_Y} {CX},{GROUND_Y} C{CX - 56},{GROUND_Y} {CX - 52},{GROUND_Y - 100} {CX},{GROUND_Y - 100} Z" fill="{main}" stroke="{dark}" stroke-width="2.5"/>'
    for px, py, r in ((-20, -60, 9), (18, -38, 7), (-8, -20, 6), (26, -72, 5)):
        out += f'<circle cx="{CX + px}" cy="{GROUND_Y + py}" r="{r}" fill="{spot}" opacity=".85"/>'
    out += f'<ellipse cx="{CX - 20}" cy="{GROUND_Y - 80}" rx="6" ry="12" fill="#fff" opacity=".5" transform="rotate(20 {CX - 20} {GROUND_Y - 80})"/>'
    if cracked:
        out += (f'<path d="M{CX - 14},{GROUND_Y - 98} l8,12 l-10,8 l12,12" fill="none" stroke="#6b5a3a" stroke-width="2.5" '
                f'stroke-linejoin="round" stroke-linecap="round"/>')
    out += "</g>"
    return out


def monster_svg(state, size=200):
    """The creature alone, standing on a little ground shadow."""
    seed = state["seed"]
    fid = form_of(state)
    md = mood(state)
    body = f'<ellipse cx="{CX}" cy="{GROUND_Y + 2}" rx="62" ry="8" fill="#000" opacity=".18"/>'
    if fid is None:
        inner = _egg(state, seed)
        if md["dirty"]:
            inner += _mood_overlays(state, 40, 50, md)
    else:
        f = FORMS[fid]
        w, h = f["body"]
        main, dark, light = palette(f["color"], seed)
        accent = _hls_to_hex(_hex_to_hls(main)[0] + 0.08, 0.62, 0.8) if not f.get("horns") == "big" else "#f4e9d8"
        accent = "#f4e9d8" if f.get("horns") in ("big", "curl", "small") else accent
        cy = GROUND_Y - h
        parts = ""
        # --- drawn behind the body ---
        parts += _wings(f.get("wings"), w, h, main, dark, light) if f.get("wings") else ""
        parts += _tail(f.get("tail"), w, h, main, accent) if f.get("tail") else ""
        if f.get("arms"):
            for sx in (-1, 1):
                parts += (f'<ellipse cx="{CX + sx * (w + 2)}" cy="{cy + h * 0.1}" rx="9" ry="{h * 0.3}" fill="{main}" '
                          f'stroke="{dark}" stroke-width="2" transform="rotate({sx * -18} {CX + sx * (w + 2)} {cy})"/>')
        # feet
        for sx in (-1, 1):
            parts += f'<ellipse cx="{CX + sx * w * 0.45}" cy="{GROUND_Y - 2}" rx="{w * 0.27}" ry="7" fill="{dark}"/>'
        # --- body ---
        parts += (f'<ellipse cx="{CX}" cy="{cy}" rx="{w}" ry="{h}" fill="{main}" stroke="{dark}" stroke-width="2.5"/>'
                  f'<ellipse cx="{CX}" cy="{cy + h * 0.35}" rx="{w * 0.62}" ry="{h * 0.52}" fill="{light}" opacity=".85"/>')
        if f.get("spots"):
            parts += _spots(w, h, dark)
        if f.get("stripes"):
            parts += _spots(w, h, dark, stripes=True)
        # --- in front of the body ---
        if f.get("ears"):
            parts += _ears(f["ears"], w, h, main, dark)
        if f.get("horns"):
            parts += _horns(f["horns"], w, h, accent)
        if f.get("spikes"):
            parts += _spikes(w, h, dark)
        if f.get("antenna"):
            parts += (f'<path d="M{CX},{GROUND_Y - 2 * h + 4} q-4,-18 8,-26" stroke="{dark}" stroke-width="3" fill="none" stroke-linecap="round"/>'
                      f'<circle cx="{CX + 8}" cy="{GROUND_Y - 2 * h - 24}" r="5" fill="#ffe27a" stroke="{dark}" stroke-width="2"/>')
        if f.get("halo"):
            parts += _halo(w, h)
        if f.get("blush"):
            for sx in (-1, 1):
                parts += f'<ellipse cx="{CX + sx * w * 0.62}" cy="{cy - h * 0.2 + h * 0.3}" rx="{w * 0.12}" ry="{h * 0.08}" fill="#ff7b9c" opacity=".55"/>'
        parts += _face(w, h, md, dark)
        if f.get("third_eye"):
            parts += (f'<circle cx="{CX}" cy="{cy - h * 0.62}" r="{max(3.5, w * 0.08)}" fill="#fff" stroke="#2b2438" stroke-width="2"/>'
                      f'<circle cx="{CX}" cy="{cy - h * 0.62}" r="{max(1.8, w * 0.04)}" fill="#e0233d"/>')
        if f.get("fangs"):
            my = cy - h * 0.2 + h * 0.42
            for sx in (-1, 1):
                parts += f'<path d="M{CX + sx * w * 0.15 - 3},{my + 1} l3,8 l3,-8 Z" fill="#fff" stroke="#2b2438" stroke-width="1"/>'
        inner = f'<g class="bob">{parts}</g>' + _mood_overlays(state, w, h, md)
    return _wrap(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="{size}" height="{size}">'
                 + STYLE + body + inner + '</svg>')


STYLE = """<style>
.bob{animation:bob 2.4s ease-in-out infinite}
.wobble{animation:wobble 2s ease-in-out infinite;transform-box:fill-box;transform-origin:50% 100%}
.blink{animation:blink 4s infinite;transform-box:fill-box;transform-origin:50% 50%}
.wag{animation:wag 1.6s ease-in-out infinite;transform-box:fill-box;transform-origin:0% 50%}
.flap{animation:flap 1.2s ease-in-out infinite;transform-box:fill-box;transform-origin:50% 80%}
.fly0{animation:fly 1.3s linear infinite}.fly1{animation:fly 1.7s linear infinite reverse}
.heart{animation:rise 3s ease-in infinite}.heart2{animation:rise 3.6s ease-in infinite .8s}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
@keyframes wobble{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.1)}}
@keyframes wag{0%,100%{transform:rotate(-6deg)}50%{transform:rotate(8deg)}}
@keyframes flap{0%,100%{transform:rotate(0)}50%{transform:rotate(-8deg)}}
@keyframes fly{0%{transform:translate(0,0)}25%{transform:translate(5px,-4px)}50%{transform:translate(0,-8px)}75%{transform:translate(-5px,-3px)}100%{transform:translate(0,0)}}
@keyframes rise{0%{transform:translateY(8px);opacity:0}30%{opacity:1}100%{transform:translateY(-14px);opacity:0}}
</style>"""


def _wrap(s):
    return s


# ---- The status card -------------------------------------------------------
def _bar(x, y, label, value, good_high=True, w=200):
    """A labelled 0..100 bar. Green when things are fine, red when they need attention."""
    ok = value >= 60 if good_high else value <= 40
    bad = value <= 30 if good_high else value >= 70
    col = "#4cd964" if ok else ("#ff5d5d" if bad else "#ffc83d")
    return (f'<text x="{x}" y="{y}" font-size="12" fill="#cfd3ff">{label}</text>'
            f'<text x="{x + w}" y="{y}" font-size="12" fill="#fff" text-anchor="end" font-weight="700">{value:.0f}</text>'
            f'<rect x="{x}" y="{y + 5}" width="{w}" height="9" rx="4.5" fill="#2a2d5a"/>'
            f'<rect x="{x}" y="{y + 5}" width="{max(0.01, w * value / 100):.1f}" height="9" rx="4.5" fill="{col}"/>')


def card_svg(state, caption=""):
    """540x300 status card: the creature on the left, name and stats on the right."""
    s = state["stats"]
    stage = state["stage"]
    fid = form_of(state)
    form_name = FORMS[fid]["name"] if fid else "Egg"
    stage_name = C.STAGES[stage].capitalize()
    nested = monster_svg(state).replace('width="200" height="200"', 'x="10" y="50" width="230" height="230"', 1)
    # strip the nested <style> duplicate is unnecessary: SVG allows it, so keep it simple
    if stage < len(C.STAGES) - 1:
        nxt, cur = C.GROWTH_AT[stage + 1], C.GROWTH_AT[stage]
        prog = max(0.0, min(1.0, (state["growth"] - cur) / (nxt - cur)))
        growth_label = f'Growth  ({state["growth"]:.0f} / {nxt}  to {C.STAGES[stage + 1]})'
    else:
        prog, growth_label = 1.0, f'Growth  ({state["growth"]:.0f}, fully grown)'
    happy, pace = stage_report(state)
    lineage = " → ".join(["egg"] + [FORMS[f]["name"] for f in state["lineage"]])
    cap = (f'<text x="270" y="278" font-size="11" fill="#ffd166" font-weight="700">{escape(caption)}</text>' if caption else "")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 300" width="540" height="300" '
        'font-family="Verdana,Arial,sans-serif">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1b1d45"/>'
        '<stop offset="1" stop-color="#2d1b4e"/></linearGradient>'
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3f8f"/>'
        '<stop offset="1" stop-color="#6a5acd"/></linearGradient></defs>'
        '<rect width="540" height="300" rx="18" fill="url(#bg)"/>'
        '<rect x="12" y="12" width="246" height="276" rx="14" fill="url(#sky)" opacity=".55"/>'
        '<rect x="12" y="236" width="246" height="52" rx="0" fill="#2a8f5a" opacity=".55"/>'
        + nested +
        f'<text x="270" y="40" font-size="22" font-weight="800" fill="#fff">{escape(state["name"])} the {escape(form_name)}</text>'
        f'<text x="270" y="60" font-size="12" fill="#b9bdf5">{stage_name} · day {_age_days(state)} · seed “{escape(str(state["seed"]))}”</text>'
        + _bar(270, 92, "Happiness", s["happiness"])
        + _bar(270, 124, "Hunger  (lower is better)", s["hunger"], good_high=False)
        + _bar(270, 156, "Cleanliness", s["cleanliness"])
        + (f'<text x="270" y="188" font-size="12" fill="#cfd3ff">{growth_label}</text>'
           f'<rect x="270" y="193" width="200" height="9" rx="4.5" fill="#2a2d5a"/>'
           f'<rect x="270" y="193" width="{max(0.01, 200 * prog):.1f}" height="9" rx="4.5" fill="#a78bfa"/>')
        + f'<text x="270" y="228" font-size="11" fill="#8f94d8">Line: {escape(lineage)}</text>'
        + f'<text x="270" y="246" font-size="11" fill="#8f94d8">Commits fed: {state["totals"]["commits"]} · feeds {state["totals"]["feeds"]} · baths {state["totals"]["cleans"]}</text>'
        + cap +
        '<text x="528" y="292" font-size="9" fill="#6b70b8" text-anchor="end">git-monster · inspired by git-bonsai</text>'
        '</svg>'
    )


def _age_days(state):
    from .rules import parse_iso
    return (parse_iso(state["last_tick"]) - parse_iso(state["born"])).days
