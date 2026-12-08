"""Builds a pixel-art creature from parts.

    genome (from the seed)  +  traits T (from stage / form / care)  ->  Sprite

* The genome picks WHICH parts: body plan, head, horns, wings, tail, eyes, markings, palette.
* The traits pick HOW BIG and HOW FIERCE: size, spikiness, sleekness, how many details.
* Every stage draws the same parts, bigger and sharper, so a baby looks like a small,
  softer version of its adult (same palette, same signature parts).

All geometry is written for an adult on a 56x56 grid and scaled by T["U"]
(baby 28x28, teen 40x40, adult 56x56). Draw order: back parts (wings, tail) ->
body -> armour -> head -> horns -> eyes (glowing pixels last).
"""
import math

from .shapes import arc_points, dither, disk, ellipse, line, lerp, polygon, tube
from .sprite import ACC, BODY, FAR, GHOST, GLOW, HORN, MEM, PLATE, Sprite


# ============================================================================
# EYES, HEADS, HORNS  (shared by every plan)
# ============================================================================
def eye_mask(x, y, n, side, lid, slant):
    """Pixels of one glowing eye (no pupil). x,y = outer-most pixel; the eye extends toward the face centre.
    n = width in pixels, side = -1 left / +1 right, slant: +1 fierce (inner end lower), -1 sad."""
    m, hot = set(), None
    for i in range(n):                         # i = 0 outer ... n-1 inner
        dx = -side * i if side else i
        shift = 0
        if slant > 0 and i >= n // 2:
            shift = 1
        if slant < 0 and i < max(1, n // 2):
            shift = 1
        m.add((int(x + dx), int(y + shift + 1)))                  # lower row: always
        if 0 < i < n - 1 and lid < 0.5:
            m.add((int(x + dx), int(y + shift)))                  # upper row: only when not half-lidded
    if n >= 3 and lid < 0.5:
        hot = (int(x - side * 1), int(y + 1))
    elif m:
        hot = sorted(m)[len(m) // 2]
    return m, hot


def eyes_front(sp, g, T, cx, cy, r):
    kind = g["eyes"]
    n = max(3, int(round(r * 0.6)))
    slant = 0 if T["sad"] else (1 if T["spiky"] > .2 or T["sleek"] > .6 else 0)
    if T["sad"]:
        slant = -1
    ey = cy - r * 0.15
    if kind == "slit":
        for s in (-1, 1):
            ox = cx + s * r * 0.62 - (1 if s < 0 else 0)
            m, hot = eye_mask(round(ox), round(ey), n, s, T["lid"], slant)
            sp.eye_pixels(m, hot)
    elif kind == "visor":
        w = int(r * 1.3)
        m = {(int(cx - w // 2 + i), int(ey + 1)) for i in range(w)}
        sp.eye_pixels(m, (int(cx), int(ey + 1)))
        if T["lid"] < .5 and r > 5:
            sp.eye_pixels({(int(cx - w // 2 + i), int(ey)) for i in range(1, w - 1) if abs(i - w / 2) < w * .25})
    elif kind == "cyclops":
        w = max(3, int(r * 0.8))
        m = {(int(cx - w // 2 + i), int(ey + 1)) for i in range(w)}
        if T["lid"] < .5:
            m |= {(int(cx - w // 2 + i), int(ey)) for i in range(1, w - 1)}
        sp.eye_pixels(m, (int(cx), int(ey + 1)))
    else:                                         # triple: two eyes and a gem on the forehead
        for s in (-1, 1):
            m, hot = eye_mask(round(cx + s * r * 0.62), round(ey + 1), max(2, n - 1), s, T["lid"], slant)
            sp.eye_pixels(m, hot)
        sp.eye_pixels({(int(cx), int(cy - r * 0.62)), (int(cx), int(cy - r * 0.62) - 1)})


FRONT_HEADS = {   # left half outline in units of r, mirrored. Pixel art likes angular outlines.
    "wedge": [(0, -1.1), (-.55, -.95), (-.95, -.4), (-.9, .2), (-.5, .78), (0, 1.1)],
    "skull": [(0, -1.05), (-.7, -.9), (-1.0, -.35), (-.95, .3), (-.55, .85), (0, 1.0)],
    "snout": [(0, -1.0), (-.75, -.85), (-1.05, -.2), (-.8, .35), (-.4, .5), (-.35, 1.05), (0, 1.15)],
    "crown": [(0, -1.25), (-.5, -1.05), (-.78, -.3), (-.62, .5), (-.3, .95), (0, 1.15)],
}
SIDE_HEADS = {    # profile facing right
    "wedge": [(-.9, -.7), (.1, -.95), (.7, -.45), (1.6, .05), (1.5, .35), (.8, .45), (.9, .85), (.1, .9), (-.7, .5), (-1, 0)],
    "skull": [(-.9, -.6), (-.2, -1.0), (.6, -.75), (1.15, -.15), (1.2, .3), (.6, .5), (.2, .9), (-.5, .85), (-1.0, .2)],
    "snout": [(-.9, -.6), (-.1, -.9), (.5, -.55), (1.9, -.15), (1.9, .25), (.8, .45), (.3, .9), (-.5, .85), (-1, .2)],
    "crown": [(-.9, -.5), (-.2, -1.0), (.6, -.65), (1.5, -.05), (1.6, .2), (.7, .4), (.2, .85), (-.5, .8), (-1, .2)],
}


def horns(sp, g, T, x, y, r, side_view=False):
    """The signature horns on a head at (x, y) with radius r."""
    style = g["horns"]
    L = 12 * T["U"] * T["horn"] * g["horn_j"] * (1 + 0.45 * T["spiky"])
    w = max(0.9, 1.35 * T["U"] * T["horn"] * (0.8 + 0.3 * T["bulk"]))
    if L < 2.2:
        return

    def one(bx, by, ang, curve, length, width, far=False):
        pts = arc_points(bx, by, ang, length, curve, 7)
        ws = [width * (1 - i / 7) ** 0.6 for i in range(8)]
        sp.paint(tube(pts, ws), FAR if far else HORN, tag="horn")

    up = -math.pi / 2
    if side_view:                                     # facing right, horns sweep up and back
        bx, by = x - r * 0.25, y - r * 0.8
        for k, dx in enumerate((3, 0)):
            far = k == 0
            if style == "swept":
                one(bx + dx, by, -2.2, -0.9, L * 1.2, w, far)
            elif style == "ram":
                one(bx + dx, by, -1.9, -4.0, L * 1.3, w * 1.2, far)
            elif style == "antler":
                one(bx + dx, by, -2.0, -0.6, L * 1.2, w, far)
                one(bx + dx - 2, by - L * 0.45, -2.7, 0.4, L * 0.6, w * 0.6, far)
            elif style == "spear":
                one(bx + dx, by, -1.75, -0.12, L * 1.4, w * 0.9, far)
            elif style == "crown":
                for j in range(3):
                    one(bx + dx - j * 2.4, by + j, -1.5 - j * 0.4, -0.2, L * (0.9 - j * 0.15), w * 0.75, far)
            elif style == "blade":
                one(bx + dx, by, -1.25, -0.2, L * 1.3, w * 1.1, far)
        return
    for s in (-1, 1):
        bx, by = x + s * r * 0.5, y - r * 0.85
        if style == "swept":
            one(bx, by, up + s * 0.6, -s * 1.0, L * 1.2, w)
        elif style == "ram":
            one(bx, by + 1, up + s * 0.5, s * 4.2, L * 1.3, w * 1.25)
        elif style == "antler":
            one(bx, by, up + s * 0.3, -s * 0.4, L * 1.2, w)
            one(bx + s * 2, by - L * 0.5, up + s * 1.0, -s * 0.4, L * 0.6, w * 0.6)
        elif style == "spear":
            one(bx, by, up + s * 0.12, -s * 0.1, L * 1.5, w * 0.95)
        elif style == "crown":
            for j in range(3):
                one(x + s * (r * 0.2 + j * r * 0.3), y - r * (1.0 - j * 0.1), up + s * (0.2 + j * 0.5),
                    -s * 0.15, L * (0.85 - j * 0.15), w * 0.7)
        elif style == "blade":
            one(bx - s * r * 0.3, by + 1, up + s * 0.3, -s * 0.2, L * 0.8, w * 0.9)
    if style == "blade":
        one(x, y - r * 0.95, up, 0, L * 1.4, w * 1.3)
    if style == "crown":
        one(x, y - r * 1.05, up, 0, L * 0.9, w * 0.8)


def archetype_back(sp, g, T, cx, cy, r, side_view=False):
    """Archetype decoration drawn BEHIND the head: aquatic sail-fin, wild fur ruff."""
    arch = T["arch"]
    if T["U"] < 0.6 or r < 4:
        return
    if arch == "aquatic":
        sx = -1 if side_view else 0
        pts = [(cx - r * .3 * (1 if side_view else 0) - (0 if side_view else r * .35), cy - r * .6),
               (cx + sx * r * 1.1 - (0 if side_view else r * .6), cy - r * 1.9), (cx + sx * r * .6, cy - r * 1.0)]
        if side_view:
            sp.paint(polygon([(cx - r * .8, cy - r * .4), (cx - r * 1.9, cy - r * 1.6), (cx - r * 1.2, cy - r * .2), (cx - r * 2.3, cy + r * .3), (cx - r * .9, cy + r * .5)]), MEM, tag="fin")
        else:
            for s_ in (-1, 1):
                sp.paint(polygon([(cx + s_ * r * .8, cy - r * .2), (cx + s_ * r * 1.9, cy - r * 1.0), (cx + s_ * r * 1.5, cy), (cx + s_ * r * 2.1, cy + r * .6), (cx + s_ * r * .9, cy + r * .5)]), MEM, tag="fin")
    elif arch == "wild":
        if side_view:
            for i in range(4):
                sp.paint(polygon([(cx - r * (.4 + i * .3), cy - r * .5 + i * r * .25), (cx - r * (1.1 + i * .3), cy + r * (.1 + i * .2)), (cx - r * (.5 + i * .3), cy + r * (.4 + i * .1))]), BODY, tag="ruff")
        else:
            for s_ in (-1, 1):
                for i in range(3):
                    sp.paint(polygon([(cx + s_ * r * .7, cy - r * .1 + i * r * .45), (cx + s_ * r * (1.7 + .15 * T["spiky"]), cy + r * (.1 + i * .45)), (cx + s_ * r * .6, cy + r * (.45 + i * .45))]), BODY, tag="ruff")


def archetype_front(sp, g, T, cx, cy, r, side_view=False):
    """Archetype decoration drawn OVER the head: radiant halo, shadow shards."""
    arch = T["arch"]
    if T["U"] < 0.6 or r < 4:
        return
    if arch == "radiant":                         # a thin glowing halo ring above the head
        rx, ry, hy = r * 1.0, r * .3, cy - r * 1.45 - (3 * T["U"])
        ring = set()
        for a in range(0, 360, 6):
            ring.add((int(cx + math.cos(math.radians(a)) * rx), int(hy + math.sin(math.radians(a)) * ry)))
        sp.glow(ring, GLOW)
    elif arch == "shadow":                        # floating dark crystal shards
        for k, (dx, dy) in enumerate(((-2.0, -.2), (2.1, .3))):
            x, y = cx + dx * r + (4 if side_view else 0), cy + dy * r
            sp.paint(polygon([(x, y - 3.2 * T["U"] - 1), (x + 1.8, y), (x, y + 3.2 * T["U"] + 1), (x - 1.8, y)]), PLATE, tag="shard")


def head_front(sp, g, T, cx, cy, r):
    W = sp.W
    style = g["head"]
    half = FRONT_HEADS[style]
    left = [(cx + x * r, cy + y * r) for x, y in half]
    full = left + [(2 * cx - x, y) for x, y in left[1:-1]][::-1]
    archetype_back(sp, g, T, cx, cy, r)
    if style in ("wedge", "snout"):                            # pointy ears / fins
        for s in (-1, 1):
            ex = cx + s * r * 0.7
            tip = (ex + s * r * 0.55, cy - r * (1.3 + .35 * T["spiky"]))
            sp.paint(polygon([(ex - s * r * .2, cy - r * .5), tip, (ex + s * r * .5, cy - r * .05)]), BODY, tag="ear")
    if style == "crown" or T["sleek"] > 0.7:                   # swept cheek blades
        for s in (-1, 1):
            pts = arc_points(cx + s * r * .65, cy + r * .1, math.pi / 2 - s * 0.85, r * 1.2, -s * 0.4, 4)
            sp.paint(tube(pts, [r * .16, r * .12, r * .05, 0]), PLATE, tag="cheek")
    sp.paint(polygon(full), BODY, tag="head")
    # brow plates: angular dark wedges that make the face look fierce
    if r > 4:
        for s in (-1, 1):
            by = cy - r * .35
            sp.paint(polygon([(cx + s * r * .08, by), (cx + s * r * .95, by - r * .22 - r * .1 * T["spiky"]),
                              (cx + s * r * .9, by + r * .08), (cx + s * r * .08, by + r * .12)]), PLATE, outline=False, tag="brow")
    # mouth: a short dark line, with fangs on fierce heads
    my = int(cy + r * .62)
    if style != "crown" and r > 4.5:
        sp.glow({(int(cx + dx), my) for dx in range(-int(r * .3), int(r * .3) + 1)}, "OUT")
        if T["fang"]:
            for s in (-1, 1):
                sp.glow({(int(cx + s * r * .28 - (1 if s < 0 else 0)), my + 1)}, ACC)
    elif r > 4.5:
        sp.glow({(int(cx + dx), my) for dx in range(-int(r * .2), int(r * .2) + 1)}, "OUT")
    eyes_front(sp, g, T, cx, cy, r)
    horns(sp, g, T, cx, cy, r, False)
    archetype_front(sp, g, T, cx, cy, r)


def head_side(sp, g, T, cx, cy, r):
    style = g["head"]
    pts = [(cx + x * r, cy + y * r) for x, y in SIDE_HEADS[style]]
    archetype_back(sp, g, T, cx, cy, r, True)
    sp.paint(polygon(pts), BODY, tag="head")
    if r > 4:
        sp.paint(polygon([(cx - r * .1, cy - r * .55), (cx + r * .8, cy - r * .35), (cx + r * .75, cy - r * .1), (cx, cy - r * .2)]),
                 PLATE, outline=False, tag="brow")
    my = int(cy + r * .36)
    if r > 4.5:
        sp.glow({(int(cx + dx), my) for dx in range(int(r * .1), int(r * .9))}, "OUT")
        if T["fang"]:
            sp.glow({(int(cx + r * .75), my + 1)}, ACC)
    kind = g["eyes"]
    n = max(2, int(round(r * .45)))
    ex, ey = cx + r * .55, cy - r * .2
    slant = -1 if T["sad"] else 1
    if kind == "visor":
        m = {(int(ex - r * .4 + i), int(ey + 1)) for i in range(int(r * 1.1))}
        sp.eye_pixels(m, (int(ex), int(ey + 1)))
    elif kind == "triple":
        m, hot = eye_mask(int(ex + 1), int(ey), n, 1, T["lid"], slant)
        sp.eye_pixels(m, hot)
        sp.eye_pixels({(int(ex - r * .6), int(ey + 1)), (int(ex - r * .9), int(ey + 2))})
    else:
        m, hot = eye_mask(int(ex + n // 2), int(ey), n + (1 if kind == "cyclops" else 0), 1, T["lid"], slant)
        sp.eye_pixels(m, hot)
    horns(sp, g, T, cx, cy, r, True)
    archetype_front(sp, g, T, cx, cy, r, True)


# ============================================================================
# WINGS
# ============================================================================
def wing(sp, g, T, rx, ry, side, view="front"):
    """One wing. Front view: side=+1 right, -1 left. Side view: side=+1 near wing, -1 far wing."""
    if T["wing"] <= 0.05:
        return
    L = 29 * T["U"] * T["wing"] * g["wing_j"] * (1 + 0.2 * T["spiky"]) * (0.9 + 0.2 * T["sleek"])
    style = g["wings"]
    far = view == "side" and side < 0
    if view == "front":
        theta, sx = -math.pi / 2 + g["wing_tilt"], side
    else:
        theta, sx = -math.pi / 2 + 0.75 + (0.18 if far else 0), -1
    nf = {"bat": 4, "blade": 6, "ghost": 5, "fin": 5}[style]
    spread = {"bat": 1.15, "blade": 0.95, "ghost": 1.2, "fin": 1.0}[style]
    tips = []
    for k in range(nf):
        a = theta - spread / 2 + spread * k / (nf - 1)
        ln = {"fin": L * (1 - 0.17 * k), "blade": L * (1 - 0.07 * abs(k - 1.3))}.get(style, L * (1 - 0.1 * k))
        tips.append((rx + sx * math.cos(a) * ln, ry + math.sin(a) * ln))
    mat = FAR if far else MEM
    if style in ("bat", "ghost", "fin"):
        poly = [(rx, ry), tips[0]]
        depth = {"bat": 0.4, "ghost": 0.5, "fin": -0.12}[style]
        for k in range(1, len(tips)):
            a, b = tips[k - 1], tips[k]
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            poly += [(lerp(mid[0], rx, depth), lerp(mid[1], ry, depth)), b]
        m = polygon(poly)
        if style == "ghost":
            sp.paint(dither(m), GHOST, outline=False, tag="wing")
        else:
            sp.paint(m, mat, tag="wing")
        for t in tips:
            mid = ((rx + t[0]) / 2, (ry + t[1]) / 2 - L * 0.04)
            sp.glow(tube([(rx, ry), mid, t], [0.5, 0.5, 0.5], 6), "GLOW" if style == "ghost" else ACC)
    else:                                                                       # blade feathers
        masks = []
        for k, t in enumerate(tips[::-1]):
            base = (rx + sx * k * 0.8, ry + k * 0.6)
            ang = math.atan2(t[1] - base[1], t[0] - base[0])
            ln = math.hypot(t[0] - base[0], t[1] - base[1])
            pts = arc_points(base[0], base[1], ang, ln, -sx * 0.25, 6)
            wd = max(1.2, 3.4 * T["U"])
            masks.append(tube(pts, [wd * .7, wd, wd, wd * .8, wd * .5, wd * .25, 0]))
        union = set().union(*masks)
        sp.paint(union, FAR if far else MEM, tag="wing")                 # base + one outline round the whole wing
        for k, m in enumerate(masks):                                     # feathers on top, no extra outline
            sp.paint(m, FAR if far else PLATE, outline=False, tag="wing")


# ============================================================================
# TAILS
# ============================================================================
def tail(sp, g, T, x, y, ang, curve, scale=1.0, width=3.0, mat=BODY):
    if T["tail"] <= 0.05:
        return
    style = g["tail"]
    L = 36 * T["U"] * T["tail"] * g["tail_j"] * scale * (0.85 + 0.3 * T["sleek"])
    if style == "scorpion":
        curve *= -1.8
        L *= 0.85
    steps = 8
    pts = arc_points(x, y, ang, L, curve, steps)
    w0 = max(1.1, width * T["U"] * T["bulk"])
    ws = [w0 * (1 - i / steps) ** 0.9 + 0.5 for i in range(steps + 1)]
    sp.paint(tube(pts, ws), mat, tag="body")
    tx, ty = pts[-1]
    pa = math.atan2(pts[-1][1] - pts[-2][1], pts[-1][0] - pts[-2][0])
    U = T["U"]
    if style == "blade":
        bl = arc_points(tx, ty, pa, 13 * U, 0, 4)
        sp.paint(tube(bl, [1, 4 * U + 1, 3.4 * U + .5, 1.4 * U, 0]), PLATE, tag="tailtip")
    elif style == "fan":
        for k in (-1, 0, 1):
            bl = arc_points(tx, ty, pa + k * 0.6, 12 * U, k * 0.2, 4)
            sp.paint(tube(bl, [1, 2.2 * U + .4, 1.8 * U, 0.8, 0]), PLATE, tag="tailtip")
    elif style == "flame":
        fl = arc_points(tx, ty, pa, 14 * U, 0.4, 5)
        sp.paint(tube(fl, [1, 3.6 * U + .5, 3 * U, 1.5, .6, 0]), GLOW, outline=False, tag="flame")
    elif style == "club":
        sp.paint(disk(tx, ty, 3.6 * U + 1), PLATE, tag="tailtip")
        for a in range(5):
            aa = a * 2 * math.pi / 5 + pa
            sp.paint(tube(arc_points(tx, ty, aa, 6.5 * U + 1.5, 0, 2), [1.2, 0]), HORN, tag="tailtip")
    elif style == "scorpion":
        sp.paint(tube(arc_points(tx, ty, pa, 8 * U + 2, 0.2, 3), [1.8, 1.2, 0]), HORN, tag="tailtip")


def back_spikes(sp, g, T, pts, size=4, flip=1):
    """A row of thorns along a line of points (beast/serpent spines)."""
    cnt = g["spike_n"] + int(T["spiky"] * 4)
    if T["U"] < 0.6:
        cnt = max(2, cnt // 2)
    for i in range(cnt):
        t = (i + 0.5) / cnt
        j = min(int(t * (len(pts) - 1)), len(pts) - 2)
        f = t * (len(pts) - 1) - j
        x = lerp(pts[j][0], pts[j + 1][0], f)
        y = lerp(pts[j][1], pts[j + 1][1], f)
        sz = size * (0.6 + 0.4 * math.sin(math.pi * t)) * (0.7 + 0.8 * T["spiky"]) * T["U"] + 1.2
        sp.paint(polygon([(x - 1.4, y), (x + 0.2 * flip, y - sz), (x + 1.4, y)]), PLATE, tag="spike")


# ============================================================================
# BODY PLANS
# ============================================================================
def plan_biped(sp, g, T):
    """Upright humanoid-ish creature, front view. Sleek = slender; bulk = brute."""
    W, U, sl, bk = sp.W, T["U"], T["sleek"], T["bulk"]
    cx = W / 2
    legL = 15 * U * T["limb"] * g["limb_j"] * (0.8 + 0.45 * sl)
    torso = 14 * U * (0.9 + 0.2 * sl)
    chest = max(2.5, 7 * U * bk ** 1.4 * (1.2 - 0.55 * sl))
    hipw = chest * 0.8
    waist = max(1.6, chest * (0.95 - 0.5 * sl))
    hip_y = W - legL
    chest_y = hip_y - torso
    r = max(3.2, 8 * U * T["head"] * g["head_j"])
    hy = chest_y - r * 0.55 + (1.5 * U if sl < .3 else 0)
    # --- behind the body: wings and tail
    for s in (-1, 1):
        wing(sp, g, T, cx + s * chest * 0.6, chest_y + 5 * U, s, "front")
    tail(sp, g, T, cx + hipw * 0.3, hip_y + 1, 0.35, -1.6, 1.0, 3.2)
    # --- legs (dark far legs not needed in front view)
    for s in (-1, 1):
        thigh, calf = max(1.3, 3.4 * U * bk * (1 - 0.35 * sl)), max(1.1, 2.4 * U * bk * (1 - 0.3 * sl))
        pts = [(cx + s * hipw * 0.55, hip_y), (cx + s * (hipw * 0.9 + 2 * U), hip_y + legL * 0.5), (cx + s * hipw * 0.8, W - 1.5)]
        sp.paint(tube(pts, [thigh, calf, max(1, calf * .8)]), BODY, tag="body")
        fx = cx + s * hipw * 0.8
        sp.paint(polygon([(fx - 2.6 * U - 1, W), (fx + 2.6 * U + 1, W), (fx + s * 3.2 * U + s, W - 1.8), (fx, W - 2.5)]), BODY, tag="foot")
        if U > 0.6:                               # toe claws
            for dx in (-1, 1):
                sp.glow({(int(fx + dx * 2.4 * U + (0 if dx > 0 else -1)), W - 1)}, ACC)
    # --- torso
    tw = [(cx - hipw, hip_y), (cx - waist, (hip_y + chest_y) / 2 + 1), (cx - chest, chest_y + 1),
          (cx - chest * 0.6, chest_y - 1), (cx + chest * 0.6, chest_y - 1), (cx + chest, chest_y + 1),
          (cx + waist, (hip_y + chest_y) / 2 + 1), (cx + hipw, hip_y)]
    sp.paint(polygon(tw), BODY, tag="body")
    # --- arms
    for s in (-1, 1):
        sh = (cx + s * chest * 0.95, chest_y + 2.5 * U)
        el = (cx + s * (chest + 4 * U * T["limb"]), chest_y + 14 * U * T["limb"])
        hand = (cx + s * (chest + 3 * U * T["limb"] + sl * 2), chest_y + 25 * U * T["limb"])
        aw = max(1.1, 2.4 * U * bk * (1 - .3 * sl))
        sp.paint(tube([sh, el, hand], [aw, aw * .85, aw * .7]), BODY, tag="body")
        for k in (-1, 0, 1):                      # claws
            if U > 0.55:
                sp.paint(tube(arc_points(hand[0], hand[1], math.pi / 2 + k * .45 * s, 5 * U + 1.5, -s * .2, 3), [.9, 0]), HORN, outline=False, tag="claw")
    # --- armour: pauldrons and a chest plate
    if T["armor"] > 0.3:
        for s in (-1, 1):
            sx_, sy_ = cx + s * chest * 1.0, chest_y + 1
            spk = 4 + 5 * T["spiky"]
            sp.paint(polygon([(sx_ - s * 2.5, sy_ - 2.5), (sx_ + s * (3 + spk * .6), sy_ - 3 - spk), (sx_ + s * 5.5, sy_ + 1.5), (sx_ + s * 3, sy_ + 4.5), (sx_ - s * 2, sy_ + 3)]),
                     PLATE, tag="plate")
        sp.paint(polygon([(cx - chest * .8, chest_y + 1), (cx + chest * .8, chest_y + 1), (cx + waist * .8, chest_y + torso * .6), (cx, chest_y + torso * .8), (cx - waist * .8, chest_y + torso * .6)]),
                 PLATE, tag="plate")
        sp.glow({(int(cx), int(chest_y + torso * .35)), (int(cx - 1), int(chest_y + torso * .35)), (int(cx), int(chest_y + torso * .35) + 1)} if T["U"] > .8 else {(int(cx), int(chest_y + torso * .35))}, GLOW)
        # tasset skirt
        for s in (-1, 1):
            sp.paint(polygon([(cx + s * 1, hip_y - 1), (cx + s * (hipw + 1.5), hip_y - 1), (cx + s * (hipw + 2.5), hip_y + 5 * U + 1), (cx + s * 2, hip_y + 6 * U + 2)]), PLATE, tag="plate")
    head_front(sp, g, T, cx, hy, r)


def plan_beast(sp, g, T):
    """Four-legged prowler, side view facing right."""
    W, U, sl, bk = sp.W, T["U"], T["sleek"], T["bulk"]
    gy = W
    leg = 13 * U * T["limb"] * g["limb_j"] * (0.9 + 0.3 * sl)
    bw = max(2.4, 7.2 * U * bk ** 1.4 * (1.1 - 0.45 * sl))
    hx, sx_ = W * 0.30, W * 0.62                         # hip / shoulder x
    by = gy - leg - bw * 0.7                             # body centre line
    r = max(3.4, 7 * U * T["head"] * g["head_j"])
    neck_top = (sx_ + 6 * U, by - 11 * U - bw * .3)
    hd = (neck_top[0] + r * .6, neck_top[1] - r * .1)
    # --- wings, tail (behind)
    for s in (-1, 1):
        wing(sp, g, dict(T, wing=T["wing"] * 0.8), sx_ - 3 * U, by - bw * .8, s, "side")
    tail(sp, g, T, hx - 3 * U, by - bw * .2, math.pi + 0.15, 1.4, 0.75, 3.2)
    # --- far legs (darker), then near legs
    def legs(shift, mat):
        fr = [(sx_ - 1 + shift, by + bw * .3), (sx_ + 2 + shift, by + bw * .3 + leg * .55), (sx_ + shift, gy - 1.2)]
        rr = [(hx + shift, by + bw * .1), (hx + 3 * U + shift, by + bw * .1 + leg * .45), (hx - 2.4 * U + shift, gy - leg * .3), (hx + shift, gy - 1.2)]
        sp.paint(tube(fr, [max(1.2, 2.6 * U * bk), max(1.1, 1.9 * U * bk), 1.3]), mat, tag="body")
        sp.paint(tube(rr, [max(1.4, 3.2 * U * bk), max(1.2, 2.2 * U * bk), 1.5, 1.3]), mat, tag="body")
        for fx in (sx_ + shift, hx + shift):
            sp.paint(polygon([(fx - 1.5, gy), (fx + 3.3 * U + 1.2, gy), (fx + 2.5 * U + 1, gy - 1.6), (fx - .5, gy - 2.2)]), mat, tag="foot")
    legs(-3 * U - 1, FAR)
    # --- torso + neck
    body_pts = [(hx - 2, by + bw * .1), (hx + 2, by - 0.2), ((hx + sx_) / 2, by - bw * .1), (sx_, by)]
    sp.paint(tube(body_pts, [bw * .85, bw * .95, bw, bw * 1.05]), BODY, tag="body")
    neck_pts = [(sx_ + 1, by - bw * .3), (sx_ + 4 * U, by - bw * .3 - 6 * U), neck_top]
    sp.paint(tube(neck_pts, [bw * .8, bw * .6, max(1.8, bw * .5)]), BODY, tag="body")
    legs(0, BODY)
    # armour
    if T["armor"] > 0.3:
        sp.paint(polygon([(sx_ - bw, by - bw * .9), (sx_ + bw * .6, by - bw * .8), (sx_ + bw * .5, by + bw * .4), (sx_ - bw * .5, by + bw * .5)]), PLATE, tag="plate")
        sp.glow({(int(sx_ - 1), int(by - bw * .1))}, GLOW)
    # spine ridge
    ridge = [(hx - 2, by - bw * .8), ((hx + sx_) / 2, by - bw * 1.0), (sx_ - 2, by - bw * 1.0)]
    back_spikes(sp, g, T, ridge, 4.0)
    head_side(sp, g, T, hd[0], hd[1], r)


def plan_serpent(sp, g, T):
    """A coiled, rearing serpent/dragon, side view facing right."""
    W, U, sl, bk = sp.W, T["U"], T["sleek"], T["bulk"]
    k = W / 56
    sp_pts = [(6 * k, W - 3 * k), (15 * k, W - 6 * k), (25 * k, W - 3 * k), (36 * k, W - 8 * k), (40 * k, W - 18 * k),
              (33 * k, W - 28 * k), (31 * k, W - 37 * k), (36 * k, W - 44 * k)]
    wd = [0.8, 2.6, 4.0, 5.0, 5.4, 4.8, 3.9, 3.4]
    wd = [max(0.8, w_ * 0.8 * bk * (1.05 - .25 * sl) * (W / 56) * (0.8 if i else 1)) if i else 0.8 for i, w_ in enumerate(wd)]
    r = max(3.6, 8 * U * T["head"] * g["head_j"])
    head = (sp_pts[-1][0] + r * .55, sp_pts[-1][1] - r * .5)
    for s in (-1, 1):
        wing(sp, g, dict(T, wing=T["wing"] * 0.65), sp_pts[-3][0] + 1, sp_pts[-3][1] - 1 * U, s, "side")
    # tail ornament continues from the tip of the coil
    tail(sp, g, T, sp_pts[0][0] - 1, sp_pts[0][1], math.pi + 0.2, 1.2, 0.35, 1.5)
    sp.paint(tube(sp_pts, wd), BODY, tag="body")
    # belly plates: a lighter stripe of ACC pixels along the inside of the coil
    if T["armor"] > 0.3:
        for nk in (-2, -3):
            x, y = sp_pts[nk]
            sp.paint(tube([(x - 3, y - 2), (x + 3, y - 2)], [1.4, 1.4]), PLATE, tag="plate")
    back_spikes(sp, g, T, [(p[0] - 2, p[1] - wd[i] + 1) for i, p in enumerate(sp_pts)][1:], 4.0)
    head_side(sp, g, T, head[0], head[1], r)


def plan_wisp(sp, g, T):
    """A hovering caster: head, slender torso that flows into a tail. Floating hands. Front view."""
    W, U, sl, bk = sp.W, T["U"], T["sleek"], T["bulk"]
    cx = W / 2
    r = max(3.2, 8 * U * T["head"] * g["head_j"])
    top = 4 * U + 1
    hy = top + r * 1.2 + 4 * U
    chest_y = hy + r * 0.9
    ch = max(2.6, 6.5 * U * bk ** 1.5 * (1.15 - 0.5 * sl))
    for s in (-1, 1):
        wing(sp, g, T, cx + s * ch * 0.6, chest_y + 4 * U, s, "front")
    # flowing lower body (the 'tail' of the wisp)
    ln = W - 3 - chest_y
    pts = [(cx, chest_y), (cx + 0.5, chest_y + ln * .3), (cx - 2 * U, chest_y + ln * .6), (cx + 2 * U, chest_y + ln * .85), (cx + 1, W - 3)]
    ws = [ch, ch * .62, ch * .55, ch * .35, 0.6]
    sp.paint(tube(pts, ws), BODY, tag="body")
    # long ribbons trailing (tail style adds its tip)
    tail(sp, g, T, cx + 2 * U, W - 6 * U - 2, 0.5, -1.2, 0.55, 1.6)
    # arms held out, hands carrying a glowing orb on one side
    for s in (-1, 1):
        sh = (cx + s * ch * .9, chest_y + 2 * U)
        el = (cx + s * (ch + 5 * U), chest_y + 9 * U)
        hand = (cx + s * (ch + 9 * U + sl * 3), chest_y + 4 * U - sl * 4 * U)
        aw = max(1.0, 2.0 * U * (1 - .25 * sl))
        sp.paint(tube([sh, el, hand], [aw, aw * .8, aw * .7]), BODY, tag="body")
        for kk in (-1, 0, 1):
            if U > .55:
                sp.paint(tube(arc_points(hand[0], hand[1], -math.pi / 2 + s * 0.6 + kk * .5, 4.5 * U + 1.2, s * .3, 3), [.8, 0]), HORN, outline=False, tag="claw")
        if s == 1 and U > .6:
            ox, oy = hand[0] + 1 * s, hand[1] - 5 * U - 2
            sp.glow(disk(ox, oy, 2.2 * U + .8), GLOW)
            sp.glow({(int(ox), int(oy))}, "HI")
    if T["armor"] > .3:                                   # collar and chest gem
        sp.paint(polygon([(cx - ch * 1.2, chest_y - 1), (cx + ch * 1.2, chest_y - 1), (cx + ch * .6, chest_y + 5 * U + 1), (cx, chest_y + 7 * U + 1), (cx - ch * .6, chest_y + 5 * U + 1)]), PLATE, tag="plate")
        sp.glow({(int(cx), int(chest_y + 3 * U)), (int(cx - 1), int(chest_y + 3 * U))}, GLOW)
        for s in (-1, 1):
            sp.paint(polygon([(cx + s * ch * .9, chest_y - 2), (cx + s * (ch * 1.2 + 3 + 4 * T["spiky"]), chest_y - 4 - 5 * T["spiky"]), (cx + s * (ch * 1.2 + 1), chest_y + 2)]), PLATE, tag="plate")
    head_front(sp, g, T, cx, hy, r)


PLANS = {"biped": plan_biped, "beast": plan_beast, "serpent": plan_serpent, "wisp": plan_wisp}


# ============================================================================
# EGG
# ============================================================================
def build_egg(g, growth_frac, S=24):
    """A runic egg. Seeded rune glyphs glow on the shell and cracks appear as it nears hatching."""
    sp = Sprite(S)
    cx, cy = S / 2, S * 0.55
    # egg = two ellipses glued: wider bottom, narrower top
    m = ellipse(cx, cy + S * .08, S * .36, S * .38) | ellipse(cx, cy - S * .12, S * .29, S * .34)
    sp.paint(m, BODY, tag="egg")
    # seeded runes
    for gi, glyph in enumerate(g["egg_runes"][:3]):
        gx, gy = cx + (gi - 1) * S * .17, cy + (-.12 + .14 * (gi % 2)) * S
        pts = [(gx + x * S * .06, gy + y * S * .09) for x, y in glyph[:4]]
        for a, b in zip(pts, pts[1:]):
            sp.glow(line(a, b, 0.45), GLOW)
    if growth_frac > 0.55:                        # cracks: dark zig-zag with a glowing seam
        zz = [(cx - 1, cy - S * .42), (cx + 1.5, cy - S * .32), (cx - .5, cy - S * .22), (cx + 2, cy - S * .12)]
        for a, b in zip(zz, zz[1:]):
            sp.glow(line(a, b, 0.3), "OUT")
        sp.glow({(int(x + 1), int(y)) for x, y in zz[:3]}, GLOW)
    return sp


# ============================================================================
# MARKINGS (drawn after shading, on the finished body colours)
# ============================================================================
def apply_markings(sp, col, g, T):
    """Pattern painted over the body pixels: runes, stripes, circuit lines, scales or chevrons."""
    style = g["marking"]
    body = [p for p, (m, pid) in sp.px.items() if m == BODY and sp.parts.get(pid, [0, 0, 0, 0, ""])[4] == "body"]
    if not body or T["U"] < 0.55:
        return
    xs = [p[0] for p in body]
    ys = [p[1] for p in body]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    bset = set(body)
    for (x, y) in body:
        if not all(((x + dx, y + dy) in bset) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            continue                                        # keep the outer rim clean
        if style == "stripes" and (x + y * 1) % 6 in (0, 1):
            col[(x, y)] = "B_D"
        elif style == "chevrons" and (y + abs(x - (x0 + x1) // 2)) % 6 == 0:
            col[(x, y)] = "ACC_D"
        elif style == "scales" and (x + (y // 2) * 3) % 4 == 0 and y % 2 == 0:
            col[(x, y)] = "B_L"
        elif style == "circuit":
            if (x % 6 == 0 and (y // 3) % 2 == 0) or (y % 7 == 0 and (x // 4) % 2 == 1):
                col[(x, y)] = "GLOW"
        elif style == "runes":
            if ((x * 7 + y * 13) % 29 == 0):
                col[(x, y)] = "GLOW"
                if (x + 1, y) in bset and (x * y) % 2 == 0:
                    col[(x + 1, y)] = "GLOW"


# ============================================================================
# PUBLIC: build a creature sprite
# ============================================================================
STAGE_GRID = {1: 28, 2: 40, 3: 56}


def traits_for(stage, look, hist, mood):
    """Turn stage + form style + evolution history into the traits T that size and sharpen the parts."""
    base = {
        1: dict(U=0.5, head=1.55, limb=0.75, horn=0.45, wing=0.0, tail=0.55, armor=0.0, fang=False),
        2: dict(U=0.72, head=1.2, limb=0.9, horn=0.75, wing=0.6, tail=0.8, armor=0.5, fang=True),
        3: dict(U=1.0, head=1.0, limb=1.0, horn=1.0, wing=1.0, tail=1.0, armor=1.0, fang=True),
    }[stage]
    T = dict(base)
    # care history nudges the style: happy -> more graceful, fast growth -> sharper and bigger
    sleek = look["sleek"] + (hist["happiness"] - 0.5) * 0.2
    spiky = look["spiky"] + (hist["pace"] - 0.5) * 0.2
    T["sleek"] = max(0.0, min(1.0, sleek))
    T["spiky"] = max(0.0, min(1.0, spiky))
    T["bulk"] = look["bulk"] * (1 + (hist["pace"] - 0.5) * 0.08)
    T["arch"] = look["arch"]
    T["sad"] = mood["sad"]
    T["lid"] = 0.6 if mood["sad"] else (0.55 if (T["sleek"] > .7 and stage == 3) else (0.3 if stage >= 2 else 0.0))
    T["stage"] = stage
    return T


def build_creature(g, T):
    S = STAGE_GRID[T["stage"]]
    sp = Sprite(S)
    PLANS[g["plan"]](sp, g, T)
    return sp
