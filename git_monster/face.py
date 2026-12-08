"""The face: big glowing eyes (with dark sockets, brows and a highlight), mouths and nostrils.

Faces are what make a sprite readable, so everything here is drawn large:
the eyes are about half of the head's half-width, with a 1-pixel dark socket around them.
"""
import math

from .shapes import ellipse, line, tube
from .sprite import HORN, OUT


def _eye(sp, ex, ey, ew, eh, style, side, T):
    """One eye centred at (ex, ey). side = -1 left eye, +1 right eye (for slants)."""
    ew, eh = max(3, ew), max(3, eh)
    sp.glow(ellipse(ex, ey, ew / 2 + 1.0, eh / 2 + 1.0), OUT)                   # dark socket
    iris = ellipse(ex, ey, ew / 2, eh / 2)
    lid = set()
    sad = T["sad"]
    top = ey - eh / 2
    for (x, y) in iris:
        u = ((x + .5 - ex) / (ew / 2)) * (-side)          # -1 outer ... +1 inner (toward the nose)
        cut = 0.0
        if style == "angry":
            cut = (u + 1) / 2 * eh * 0.55
        elif style == "visor":
            cut = 0
        if sad:                                            # droopy: outer end falls, inner end up
            cut = max(cut, (1 - u) / 2 * eh * 0.6)
        elif T["lid"] > 0:
            cut = max(cut, eh * T["lid"] * 0.6)
        if y + .5 - top < cut:
            lid.add((x, y))
    iris -= lid
    sp.eye_pixels(iris)
    # pupil
    px = int(math.floor(ex + (-side) * 0.5)) if ew >= 5 else int(math.floor(ex))
    pup = set()
    if style in ("orb", "angry"):
        pup = {(x, y) for (x, y) in iris if x in (px,) and y >= top + eh * 0.15}
    elif style == "slit":
        pup = {(x, y) for (x, y) in iris if x == px}
        pup |= {(px + 1, y) for (x, y) in iris if x == px and ew >= 6}
    elif style == "round" and ew >= 4:
        cy_ = int(round(ey))
        pup = {(px, cy_), (px + 1, cy_), (px, cy_ + 1), (px + 1, cy_ + 1)} & iris
    if pup:
        for p in pup:
            sp.px[p] = (OUT, -2)
            sp.eyes.add(p)
    if style != "hollow" and ew >= 4:                       # highlight, top-left of the iris
        cand = sorted(iris - pup, key=lambda p: (p[1], p[0]))
        if cand:
            h = cand[0]
            sp.px[h] = ("HI", -2)
            sp.eyes.add(h)
    return iris


def eyes(sp, g, T, cx, hy, hh, hw, prof):
    """Draw the eyes for head centre (cx, hy), half-height hh, half-width hw. `prof(t)` = head half-width fraction."""
    n, style = g["eye_n"], g["eye_style"]
    u = max(0.5, T["S"] / 56)
    big = 1.0 if T["stage"] == 3 else (1.12 if T["stage"] == 2 else 1.28)       # younger = bigger eyes
    es = g["eye_s"] * big
    ey = hy - hh * 0.04
    slant_style = style
    if style in ("angry", "slit", "visor") and T["spike"] < 0.0:
        slant_style = "orb"
    out = []
    if style == "visor" or n == 1:
        w = int(round(min(hw * 1.5, hw * (1.75 if style == "visor" else 1.0) * es)))
        h = max(3, int(round(w * (0.38 if style == "visor" else 0.85))))
        if style == "visor":
            sp.glow({(x, y) for x in range(int(cx - w / 2) - 1, int(cx + w / 2) + 2) for y in range(int(ey - h / 2) - 1, int(ey + h / 2) + 2)
                     if abs(x + .5 - cx) <= w / 2 + 1 and abs(y + .5 - ey) <= h / 2 + 1}, OUT)
            band = {(x, y) for x in range(int(cx - w / 2), int(cx + w / 2) + 1) for y in range(int(ey - h / 2), int(ey + h / 2) + 1)
                    if abs(x + .5 - cx) <= w / 2 and abs(y + .5 - ey) <= h / 2}
            sp.eye_pixels(band)
            hi = sorted(band, key=lambda p: (p[1], p[0]))
            if hi:
                sp.px[hi[0]] = ("HI", -2)
                sp.eyes.add(hi[0])
            out.append((cx, ey, w, h, 1))
        else:
            _eye(sp, cx, ey, w, h, "orb" if style == "hollow" else slant_style, 1, T)
            out.append((cx, ey, w, h, 1))
    else:
        dx = hw * (0.50 if n != 4 else 0.52)
        ew = int(round(hw * 0.56 * es))
        eh = int(round(ew * (0.78 if style in ("angry", "slit") else 0.95)))
        for s in (-1, 1):
            _eye(sp, cx + s * dx, ey + (hh * 0.06 if n == 4 else 0), ew, eh, slant_style, s, T)
            out.append((cx + s * dx, ey, ew, eh, s))
        if n == 3:
            _eye(sp, cx, hy - hh * 0.58, max(3, ew // 2), max(3, ew // 2), "hollow", 1, T)
        elif n == 4:
            for s in (-1, 1):
                _eye(sp, cx + s * dx * 0.95, hy - hh * 0.52, max(3, ew // 2), max(3, ew // 2), "hollow", s, T)
    return out


def brows(sp, g, T, eye_list):
    """A dark brow ridge over each eye: slanted down toward the nose (fierce) or drooping (sad)."""
    if not g["brow"] or g["eye_style"] in ("hollow", "visor") or g["eye_n"] == 1:
        return
    for (ex, ey, ew, eh, side) in eye_list[:2]:
        y = ey - eh / 2 - 1.8
        drop = -1.4 if T["sad"] else 1.6                      # inner end lower = fierce
        outer = (ex + side * (ew / 2 + 1), y - drop / 2 * 0.0)
        inner = (ex - side * (ew / 2 + 1), y + drop)
        sp.glow(line(outer, inner, 0.55), OUT)


def mouth(sp, g, T, cx, hy, hh, hw, prof):
    kind = g["mouth"]
    if kind == "none":
        return
    my = hy + hh * 0.62
    t = (my - (hy - hh)) / (2 * hh)
    mhw = max(2.0, min(hw * 0.5, prof(t) * hw * 0.85))
    ft = max(2, int(round(hh * 0.28)))
    if kind == "fangs":
        sp.glow(line((cx - mhw, my), (cx + mhw, my), 0.5), OUT)
        for s in (-1, 1):
            x = int(cx + s * mhw * 0.62 - (1 if s < 0 else 0))
            tooth = {(x + i, int(my) + 1 + j) for j in range(ft) for i in range(2 if j < ft - 1 else 1)}
            if ft >= 3:
                tooth = {(x + i, int(my) + 1 + j) for j in range(ft) for i in range(2) if not (j == ft - 1 and i == 1)}
            sp.glow(tooth, "HI")
    elif kind == "grin":
        pts = [(cx - mhw, my - 1.2), (cx - mhw * .5, my + .6), (cx + mhw * .5, my + .6), (cx + mhw, my - 1.2)]
        sp.glow(line(pts[0], pts[1], .5) | line(pts[1], pts[2], .5) | line(pts[2], pts[3], .5), OUT)
        row = {(int(cx - mhw * .5) + i, int(my + 1.6)) for i in range(0, int(mhw), 1) if i % 2 == 0}
        row |= {(int(cx + mhw * .5) - i - 1, int(my + 1.6)) for i in range(0, int(mhw), 1) if i % 2 == 0}
        sp.glow(row, "HI")
    elif kind == "maw":
        rx, ry = mhw * 0.85, max(2.0, hh * 0.22)
        sp.glow(ellipse(cx, my + 1, rx + 1, ry + 1), OUT)
        inner = ellipse(cx, my + 1, rx, ry)
        sp.glow(inner, "OUT")
        sp.glow({(x, y) for (x, y) in inner if y == int(my + 1 - ry + 0.6) and (x + 1) % 2 == 0}, "HI")
        sp.glow({(x, y) for (x, y) in inner if y >= int(my + 1 + ry - 1.4) and abs(x + .5 - cx) < rx * .5}, "ACC_D")
    elif kind == "beak":
        L = hh * 0.8
        w = hw * 0.45
        from .shapes import polygon
        sp.paint(polygon([(cx - w, my - L * .55), (cx + w, my - L * .55), (cx + w * .35, my + L * .45), (cx, my + L * .62),
                          (cx - w * .35, my + L * .45)]), HORN, tag="beak")
        sp.glow(line((cx - w * .6, my - L * .02), (cx + w * .6, my - L * .02), .4), OUT)
    elif kind == "tusks":
        sp.glow(line((cx - mhw * .8, my + .5), (cx + mhw * .8, my + .5), .5), OUT)
        for s in (-1, 1):
            pts = [(cx + s * mhw * .85, my + 1.5), (cx + s * (mhw * .95 + 1), my - hh * .12), (cx + s * mhw * .7, my - hh * .38)]
            sp.paint(tube(pts, [1.6, 1.3, 0.4]), HORN, tag="tusk")
    elif kind == "mandibles":
        sp.glow(line((cx - mhw * .5, my), (cx + mhw * .5, my), .5), OUT)
        for s in (-1, 1):
            pts = [(cx + s * mhw * .75, my - .5), (cx + s * (mhw * .95), my + hh * .35), (cx + s * mhw * .25, my + hh * .5)]
            sp.paint(tube(pts, [1.7, 1.3, 0.4]), HORN, tag="mand")
    else:                                              # smirk
        sp.glow(line((cx - mhw * .6, my + .8), (cx + mhw * .2, my + .8), .5) | line((cx + mhw * .2, my + .8), (cx + mhw * .8, my - .6), .5), OUT)
        sp.glow({(int(cx + mhw * .1), int(my + 1.8))}, "HI")


def nostrils(sp, g, cx, hy, hh):
    if g["nostrils"] and g["mouth"] not in ("beak",):
        y = int(hy + hh * 0.30)
        sp.glow({(int(cx) - 2, y), (int(cx) + 1, y)}, OUT)
