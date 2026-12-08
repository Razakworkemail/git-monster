"""Builds a random pixel-art creature from the genome (seed) plus care traits.

    genome (from the seed: which parts)  +  traits T (stage + care: how big / fierce / bright)  ->  Sprite

Nothing here is a hand-designed monster. A creature is a front-facing, left-right symmetric stack of
randomly chosen parts: legs (or a coil / wisp tail), torso, arms, a head with a face, horns or ears,
wings, a tail and armour. The only hand-drawn thing is the egg.

Everything is laid out for an adult on a 56x56 grid and scaled to the stage's grid
(baby 28, teen 40, adult 56). Draw order: wings -> tail -> legs -> torso -> armour -> arms ->
head decorations -> head -> face (glowing pixels last).
"""
import hashlib
import math

from . import face as F
from .shapes import arc_points, dither, disk, ellipse, line, lerp, mirror, polygon, tube
from .sprite import ACC, BODY, GHOST, GLOW, HORN, MEM, PLATE, Sprite

STAGE_GRID = {1: 28, 2: 40, 3: 56}

# Traits of each stage before care is applied (S = the sprite grid size in pixels).
STAGE_BASE = {
    1: dict(S=28, head=1.5, torso=.8, torso_w=.78, limb=.62, horn=.5, wing=0.0, tail=.6, armor=0.0, fill=.88, eyes=1.0),
    2: dict(S=40, head=1.2, torso=.92, torso_w=.92, limb=.85, horn=.78, wing=.62, tail=.85, armor=.6, fill=.9, eyes=1.0),
    3: dict(S=56, head=1.0, torso=1.0, torso_w=1.0, limb=1.0, horn=1.0, wing=1.0, tail=1.0, armor=1.0, fill=.94, eyes=1.0),
}

# ---- profiles: (t from top 0..1, half-width as a fraction of the maximum) ----------------
TORSO_PROF = {
    "egg": [(0, .45), (.14, .82), (.42, 1), (.72, .95), (.93, .66), (1, .42)],
    "barrel": [(0, .72), (.1, .96), (.5, 1), (.9, .92), (1, .74)],
    "vtaper": [(0, 1), (.25, .96), (.7, .58), (1, .46)],
    "pear": [(0, .46), (.3, .7), (.75, 1), (1, .9)],
    "slim": [(0, .66), (.3, .7), (.62, .56), (1, .64)],
    "diamond": [(0, .42), (.42, 1), (1, .38)],
    "blob": [(0, .55), (.2, .92), (.6, 1), (1, .86)],
    "bell": [(0, .38), (.5, .72), (1, 1)],
}
HEAD_PROF = {
    "round": [(0, .38), (.12, .78), (.36, 1), (.68, .98), (.9, .72), (1, .36)],
    "square": [(0, .72), (.07, .96), (.12, 1), (.9, 1), (.97, .88), (1, .66)],
    "wedge": [(0, .72), (.1, 1), (.42, 1), (.78, .58), (1, .22)],
    "oval": [(0, .34), (.12, .74), (.4, .96), (.72, .86), (.93, .56), (1, .32)],
    "skull": [(0, .52), (.12, .92), (.45, 1), (.58, .84), (.66, .62), (1, .56)],
    "bucket": [(0, .86), (.1, 1), (.9, 1), (1, .84)],
    "pointy": [(0, .18), (.3, .78), (.55, 1), (.82, .8), (1, .45)],
    "toad": [(0, .5), (.14, .88), (.45, 1), (.8, .92), (1, .62)],
}
HEAD_AR = {"round": 1.0, "square": 1.05, "wedge": 1.0, "oval": .85, "skull": .95, "bucket": 1.05, "pointy": .95, "toad": 1.3}
LEG_H = {"stub2": 7, "long2": 14, "digit2": 13, "spider4": 12, "tentacles": 12, "coil": 15, "float": 13, "golem": 8}
TOP_H = {"none": 0, "horns": 11, "ram": 9, "antlers": 14, "unicorn": 12, "cat_ears": 8, "long_ears": 14, "frill": 10,
         "mohawk": 9, "antennae": 12, "crown": 7, "halo": 7}


def prof_w(pts, t):
    t = max(0.0, min(1.0, t))
    for (t0, w0), (t1, w1) in zip(pts, pts[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0 + 1e-9)
            f = 0.5 * f + 0.5 * f * f * (3 - 2 * f)
            return w0 + (w1 - w0) * f
    return pts[-1][1]


def body_mask(cx, y0, h, hw, pts):
    m = set()
    for y in range(int(round(y0)), int(round(y0 + h))):
        w = prof_w(pts, (y + .5 - y0) / max(h, 1)) * hw
        for x in range(int(cx - w) - 1, int(cx + w) + 2):
            if abs(x + .5 - cx) <= w:
                m.add((x, y))
    return m


def limb(p0, p1, w0, w1, bend=0.0, wm=None):
    """A tapered tube from p0 to p1 that bows sideways by `bend` pixels in the middle."""
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    d = math.hypot(dx, dy) or 1
    mid = (mx - dy / d * bend, my + dx / d * bend)
    return tube([p0, mid, p1], [max(.7, w0), max(.7, wm if wm is not None else (w0 + w1) / 2), max(.45, w1)])


class Lay:
    """All the positions for one creature (pixels on the stage grid)."""


def layout(g, T):
    S = T["S"]
    u = S / 56.0
    L = Lay()
    L.S, L.cx = S, S // 2
    head_h = 19 * g["head_s"] * T["head"]
    head_w = head_h * g["head_ar"] * HEAD_AR[g["head"]]
    if g["head"] == "toad":
        head_h *= 0.82
    torso_h = 19 * g["torso_h"] * T["torso"] * (1 - 0.12 * T["hunch"])
    torso_w = 22 * g["torso_w"] * T["bulk"] * T["torso_w"]
    leg_h = LEG_H[g["legs"]] * g["leg_s"] * T["limb"]
    neck_ov = (g["neck"] + 0.4 * T["hunch"]) * head_h
    top_h = TOP_H[g["top"]] * g["top_s"] * T["horn"]
    total = 0.9 * top_h + head_h + torso_h - neck_ov + leg_h
    width = max(torso_w, head_w)
    s = min(u * T["fill"] * 1.15, (S - 6) / total, (S - 5) / width)
    L.s = s
    gy = S - 2
    L.gy = gy
    L.leg_px = leg_h * s
    L.ty1 = gy - L.leg_px + 2.0
    L.th = torso_h * s
    L.ty0 = L.ty1 - L.th
    L.tw = torso_w * s
    L.hh = head_h * s
    L.hw = head_w * s / 2
    L.hy0 = L.ty0 + neck_ov * s - L.hh
    L.hyc = L.hy0 + L.hh / 2
    L.tprof = TORSO_PROF[g["torso"]]
    L.hprof = HEAD_PROF[g["head"]]
    L.top_px = top_h * s
    return L


def thalf(L, t):
    """Half-width of the torso at relative height t (0 top .. 1 bottom)."""
    return prof_w(L.tprof, t) * L.tw / 2


def put(sp, S, mask, mat, sym=True, outline=True, tag="body"):
    sp.paint(mask, mat, outline=outline, tag=tag)
    if sym:
        sp.paint(mirror(mask, S), mat, outline=outline, tag=tag)


# ============================================================================
# WINGS
# ============================================================================
def wings(sp, g, T, L):
    kind = g["wings"]
    if kind == "none" or T["wing"] <= 0.05:
        return
    S, s, cx = L.S, L.s, L.cx
    rx, ry = cx + thalf(L, 0.2) * 0.45, L.ty0 + L.th * 0.2
    tilt = g["wing_tilt"] * (1 - 0.45 * T["hunch"])
    W = 26 * s * g["wing_s"] * T["wing"]
    W = min(W, S / 2 - 2 - (rx - cx))
    W = min(W, (ry - 1) / (0.95 * tilt + 0.01)) if kind in ("bat", "blade") else min(W, ry * 1.2)
    if W < 4:
        return
    if kind == "bat":
        tips = [(rx + W * .42, ry - W * .95 * tilt), (rx + W * 1.0, ry - W * .45 * tilt), (rx + W * .92, ry + W * .18)]
        pts = [(rx, ry + W * .12), tips[0]]
        for a, b in zip(tips, tips[1:]):
            pts += [((a[0] + b[0]) / 2 - W * .12, (a[1] + b[1]) / 2 + W * .12), b]
        pts += [(rx + W * .35, ry + W * .42)]
        put(sp, S, polygon(pts), MEM, tag="wing")
        for tp in tips:
            put(sp, S, tube([(rx, ry), ((rx + tp[0]) / 2, (ry + tp[1]) / 2 - 1), tp], [1.5, 1.1, .6]), PLATE, outline=False, tag="wing")
    elif kind == "blade":
        n = 4 if T["stage"] == 3 else 3
        ms = []
        for k in range(n):
            ang = -math.pi / 2 + (0.35 + 0.34 * k) * (1.0 if tilt > .6 else 1.3) - 0.1
            L_ = W * (1.0 - 0.1 * k)
            pts = arc_points(rx, ry + k * 0.8, ang - 0.15 * (1 - tilt), L_, -0.25, 5)
            ms.append(tube(pts, [1.2, 2.5 * s + .9, 2.2 * s + .6, 1.3, 0.3, 0.3]))
        un = set().union(*ms)
        put(sp, S, un, MEM, tag="wing")
        for m in ms:
            put(sp, S, m, PLATE, outline=False, tag="wing")
    elif kind == "butterfly":
        a = ellipse(rx + W * .5, ry - W * .42 * tilt, W * .5, W * .42)
        b = ellipse(rx + W * .38, ry + W * .2, W * .34, W * .28)
        put(sp, S, a | b, MEM, tag="wing")
        if W > 8:
            for ang_ in (-.2, -.7, -1.2):                      # veins
                put(sp, S, line((rx + 1, ry - 1), (rx + math.cos(ang_) * W * .95, ry - W * .42 * tilt * 0 + math.sin(ang_) * W * .75)), PLATE, outline=False, tag="wing")
            sp.glow({(int(rx + W * .55), int(ry - W * .45 * tilt)), (int(rx + W * .55) + 1, int(ry - W * .45 * tilt))}, GLOW)
            sp.glow({(int(cx * 2) - 1 - int(rx + W * .55), int(ry - W * .45 * tilt)),
                     (int(cx * 2) - 2 - int(rx + W * .55), int(ry - W * .45 * tilt))}, GLOW)
    elif kind == "ghost":
        m = ellipse(rx + W * .42, ry - W * .45 * tilt, W * .42, W * .85 * min(1, tilt + .2))
        put(sp, S, dither(m), GHOST, outline=False, tag="wing")
        put(sp, S, {p for p in m if (p[0] + p[1]) % 2 == 0 and ellipse(rx + W * .42, ry - W * .45 * tilt, W * .3, W * .6).__contains__(p)}, ACC, outline=False, tag="wing")
    else:                                                # fins: two small leaves
        put(sp, S, tube([(rx, ry + 1), (rx + W * .45, ry - W * .15), (rx + W * .75, ry - W * .45 * tilt)], [1.3, 3.0 * s + .8, .3]), MEM, tag="wing")
        put(sp, S, tube([(rx, ry + 3), (rx + W * .4, ry + W * .2), (rx + W * .62, ry + W * .08)], [1.0, 2.2 * s + .6, .3]), MEM, tag="wing")


# ============================================================================
# TAIL (one side only: this is what makes a creature look hand-made)
# ============================================================================
def tail(sp, g, T, L):
    kind = g["tail"]
    if kind == "none" or T["tail"] <= 0.05 or g["legs"] in ("coil", "float", "tentacles"):
        return
    S, s, cx = L.S, L.s, L.cx
    d = g["tail_side"]
    x0, y0 = cx + d * thalf(L, 0.85) * 0.7, L.ty1 - 3
    Ln = 22 * s * g["tail_s"] * T["tail"]
    ang = math.atan2(0.1, d)                                  # out sideways, then it curves up
    pts = arc_points(x0, y0, ang, Ln, -d * (3.4 if kind == "scorpion" else 1.9), 8)
    w0 = max(1.3, 3.2 * s * T["bulk"])
    ws = [w0 * (1 - i / 8) ** .8 + .5 for i in range(9)]
    sp.paint(tube(pts, ws), BODY, tag="limb")
    tx, ty = pts[-1]
    pa = math.atan2(pts[-1][1] - pts[-2][1], pts[-1][0] - pts[-2][0])
    k = max(.8, s)
    if kind == "spade":
        sp.paint(polygon([(tx, ty), (tx + math.cos(pa - 1.1) * 5 * k, ty + math.sin(pa - 1.1) * 5 * k),
                          (tx + math.cos(pa) * 8 * k, ty + math.sin(pa) * 8 * k),
                          (tx + math.cos(pa + 1.1) * 5 * k, ty + math.sin(pa + 1.1) * 5 * k)]), PLATE, tag="tailtip")
    elif kind == "flame":
        sp.paint(tube(arc_points(tx, ty, pa - d * 0.2, 11 * k, -d * .5, 5), [1, 3.2 * k, 2.6 * k, 1.4, .6, 0]), GLOW, outline=False, tag="flame")
    elif kind == "club":
        sp.paint(disk(tx, ty, 3.3 * k), PLATE, tag="tailtip")
    elif kind == "fan":
        for j in (-1, 0, 1):
            sp.paint(tube(arc_points(tx, ty, pa + j * .65, 9 * k, j * .2, 4), [1, 2 * k + .4, 1.6 * k, .7, 0]), PLATE, tag="tailtip")
    elif kind == "scorpion":
        sp.paint(tube(arc_points(tx, ty, pa, 6 * k, -d * .5, 3), [1.5, 1.2, .5, 0]), HORN, tag="tailtip")


# ============================================================================
# LEGS
# ============================================================================
def legs(sp, g, T, L):
    kind = g["legs"]
    S, s, cx, gy = L.S, L.s, L.cx, L.gy
    hip_y = L.ty1 - 3
    base = thalf(L, 0.9)
    lw = max(1.5, 3.0 * s * T["bulk"])
    if kind in ("stub2", "long2", "digit2"):
        off = max(base * 0.55, 3.5 * s)
        lw = lw * (1.25 if kind == "stub2" else 0.9)
        foot_y = gy - 1.4
        if kind == "digit2":
            pts = [(cx + off, hip_y), (cx + off + 4.5 * s, (hip_y + foot_y) / 2 - 1), (cx + off + 1.5 * s, foot_y - 1)]
            m = tube(pts, [lw, lw * .85, lw * .75])
        else:
            m = limb((cx + off, hip_y), (cx + off + 1.5 * s, foot_y - 1), lw, lw * .8, bend=1.5 * s)
        fx_ = cx + off + (1.5 * s if kind != "digit2" else 1.5 * s)
        m |= ellipse(fx_ + 1, foot_y, lw + 2.2 * s, 1.7)
        put(sp, S, m, BODY, tag="limb")
        for sgn in (-1, 1):                               # claws
            if s >= .6:
                cl = {(int(cx + sgn * (fx_ + lw + 2.0) - (1 if sgn < 0 else 0)), int(foot_y) + 1)}
                sp.glow(cl, "ACC")
    elif kind == "spider4":
        for k, (hf, kd) in enumerate(((0.5, 1.0), (0.88, 1.3))):
            hx, hy = cx + base * hf * 0.9, hip_y - 2 + k * 3
            knee = (hx + 7 * s * kd, hy - 4 * s)
            foot = (hx + 10 * s * kd, gy - 1.5)
            m = tube([(hx, hy), knee, foot], [1.7 * s + .5, 1.3, .8])
            put(sp, S, m, BODY, tag="limb")
    elif kind == "tentacles":
        n = 5
        ph = int(hashlib.sha256(str(g["seed"]).encode()).hexdigest()[:4], 16) / 65535 * 6.28
        for i in range(n):
            f = (i - (n - 1) / 2) / ((n - 1) / 2)
            x0 = cx + f * base * 0.8
            Lh = L.leg_px * (0.95 - 0.12 * abs(f))
            pts = [(x0, L.ty1 - 3)]
            for j in range(1, 5):
                pts.append((x0 + f * j * 1.3 * s + math.sin(ph + i * 1.3 + j * 1.2) * 2.2 * s, L.ty1 - 3 + Lh * j / 4))
            sp.paint(tube(pts, [2.0 * s * T["bulk"] + .5, 1.6 * s + .3, 1.1, .8, .5]), BODY, tag="limb")
    elif kind == "coil":
        d = g["tail_side"]
        h = L.leg_px
        pts = [(cx, L.ty1 - 3), (cx + d * base * 0.9, L.ty1 + h * .25), (cx - d * base * 0.4, L.ty1 + h * .62),
               (cx + d * base * 0.95, gy - 2.2), (cx + d * base * 1.45, gy - 5.5)]
        sp.paint(tube(pts, [max(3, base * .6), max(3.2, base * .55), 2.6 * s + .5, 1.8 * s + .3, .8]), BODY, tag="limb")
    elif kind == "float":
        d = g["tail_side"]
        h = L.leg_px
        pts = [(cx, L.ty1 - 3), (cx + d * 2.5 * s, L.ty1 + h * .4), (cx - d * 1.5 * s, gy - 4)]
        sp.paint(tube(pts, [max(2.5, base * .55), max(1.8, base * .3), .8]), BODY, tag="limb")
        sp.paint(tube([(cx - d * 1.5 * s, gy - 4), (cx - d * 2 * s, gy - 2.5)], [1.2, 0.5]), GLOW, outline=False, tag="flame")
    else:                                                # golem: floating blocks
        off = max(base * .5, 4 * s)
        for sgn in (-1, 1):
            bx = cx + sgn * off
            put(sp, S, {(x, y) for x in range(int(bx - 3 * s - 1), int(bx + 3 * s + 1)) for y in range(int(gy - 6 * s - 1), int(gy - 1))
                        if abs(x + .5 - bx) <= 3 * s + 1}, PLATE, sym=False, tag="limb")


# ============================================================================
# ARMS
# ============================================================================
def arms(sp, g, T, L):
    kind = g["arms"]
    if kind == "none":
        return
    S, s, cx = L.S, L.s, L.cx
    sx = cx + thalf(L, 0.22) * 0.92
    sy = L.ty0 + L.th * 0.22
    A = 11 * s * g["arm_s"] * T["limb"] * T["bulk"] ** 0.3
    pose = g["arm_pose"] * (1 - 0.6 * T["hunch"])
    th = 0.15 + pose * 0.95
    w = max(1.4, 2.4 * s * T["bulk"])
    ex, ey = sx + math.sin(th) * A, sy + math.cos(th) * A
    if kind == "stub":
        m = limb((sx, sy), (ex, ey), w * 1.2, w, bend=1.0) | disk(ex, ey, w * 1.1)
        put(sp, S, m, BODY, tag="limb")
    elif kind == "claw":
        m = limb((sx, sy), (ex, ey), w * 1.1, w * .8, bend=2 * s)
        put(sp, S, m, BODY, tag="limb")
        for j in (-1, 0, 1):
            a = th + j * .5
            put(sp, S, tube([(ex, ey), (ex + math.sin(a) * 4 * s, ey + math.cos(a) * 4 * s + .5)], [1.0, .3]), HORN, outline=False, tag="claw")
    elif kind == "blade":
        m = limb((sx, sy), (sx + math.sin(th) * A * .55, sy + math.cos(th) * A * .55), w, w * .9)
        put(sp, S, m, BODY, tag="limb")
        bx, by = sx + math.sin(th) * A * .5, sy + math.cos(th) * A * .5
        put(sp, S, tube([(bx, by), (bx + math.sin(th) * A * .55, by + math.cos(th) * A * .55), (bx + math.sin(th) * A * 1.05, by + math.cos(th) * A * 1.05 + 1)],
                        [w * .8, w * 1.5, 0.3]), PLATE, tag="blade")
    elif kind == "fist":
        m = limb((sx, sy), (ex, ey), w * 1.7, w * 1.4, bend=1.5 * s) | disk(ex, ey + 1, w * 1.9)
        put(sp, S, m, BODY, tag="limb")
        put(sp, S, disk(ex, ey + 1, w * 1.4), PLATE, tag="gauntlet")
    elif kind == "tentacle":
        ph = (sum(map(ord, str(g["seed"]))) % 6)
        pts = [(sx, sy), (sx + 4 * s, sy + 3 * s), (sx + 3 * s + math.sin(ph) * 3, sy + 7 * s), (sx + 7 * s, sy + 10 * s + 2),
               (sx + 5 * s, sy + 14 * s + 2)]
        put(sp, S, tube(pts, [w * 1.1, w, w * .8, w * .5, .4]), BODY, tag="limb")
    elif kind == "four":
        for dy, k in ((0, 1.0), (L.th * 0.28, 0.8)):
            sx2 = cx + thalf(L, 0.22 + dy / max(L.th, 1)) * 0.92
            ex2, ey2 = sx2 + math.sin(th + .1) * A * k, sy + dy + math.cos(th + .1) * A * k
            put(sp, S, limb((sx2, sy + dy), (ex2, ey2), w * k, w * .7 * k, bend=1.2) | disk(ex2, ey2, w * .9 * k), BODY, tag="limb")
    else:                                                # raised: arms up like a roar
        ex, ey = sx + A * .75, sy - A * .35
        m = tube([(sx, sy), (sx + A * .55, sy + A * .25), (ex, ey)], [w * 1.1, w, w * .8])
        put(sp, S, m, BODY, tag="limb")
        for j in (-1, 0, 1):
            put(sp, S, tube([(ex, ey), (ex + (j * 1.5 + 1) * s, ey - 4 * s)], [1.0, .3]), HORN, outline=False, tag="claw")


# ============================================================================
# HEAD DECORATIONS
# ============================================================================
def head_top(sp, g, T, L):
    kind = g["top"]
    if kind == "none" or L.top_px < 2.0:
        return
    S, s, cx = L.S, L.s, L.cx
    hy0, hw, hh = L.hy0, L.hw, L.hh
    Ln = L.top_px * (1 + 0.5 * T["spike"] * 0.0)
    w = max(1.0, 2.1 * s * (0.85 + 0.3 * T["bulk"]) * (0.8 + 0.4 * T["spike"]))
    up = -math.pi / 2

    def horn(bx, by, ang, curve, ln, wd, mat=HORN):
        pts = arc_points(bx, by, ang, ln, curve, 7)
        ws = [wd * (1 - i / 7) ** .6 for i in range(8)]
        put(sp, S, tube(pts, ws), mat, sym=False, tag="horn")

    if kind == "horns":
        for sg in (-1, 1):
            horn(cx + sg * hw * .5, hy0 + hh * .18, up + sg * .55, -sg * 1.0, Ln * 1.2, w)
    elif kind == "ram":
        for sg in (-1, 1):
            horn(cx + sg * hw * .55, hy0 + hh * .22, up + sg * .9, sg * 3.6, Ln * 1.35, w * 1.3)
    elif kind == "antlers":
        for sg in (-1, 1):
            bx, by = cx + sg * hw * .4, hy0 + hh * .15
            horn(bx, by, up + sg * .25, -sg * .35, Ln * 1.15, w)
            horn(bx + sg * 1.5, by - Ln * .5, up + sg * 1.0, -sg * .35, Ln * .55, w * .65)
            horn(bx + sg * .5, by - Ln * .85, up + sg * .5, -sg * .3, Ln * .4, w * .5)
    elif kind == "unicorn":
        horn(cx, hy0 + hh * .12, up, 0, Ln * 1.35, w * 1.3)
        sp.glow({(cx, int(hy0 - Ln * 1.2))}, "HI")
    elif kind == "cat_ears":
        for sg in (-1, 1):
            ex = cx + sg * hw * .62
            m = polygon([(ex - sg * hw * .45, hy0 + hh * .32), (ex + sg * hw * .15, hy0 - Ln * .85), (ex + sg * hw * .6, hy0 + hh * .38)])
            sp.paint(m, BODY, tag="ear")
            inner = polygon([(ex - sg * hw * .2, hy0 + hh * .3), (ex + sg * hw * .12, hy0 - Ln * .35), (ex + sg * hw * .38, hy0 + hh * .34)])
            sp.glow(inner, "ACC_D")
    elif kind == "long_ears":
        for sg in (-1, 1):
            bx, by = cx + sg * hw * .5, hy0 + hh * .2
            m = tube(arc_points(bx, by, up + sg * .45, Ln * 1.2, -sg * .6, 6), [w * 1.6, w * 2.2, w * 2.0, w * 1.3, w * .6, .4, .3])
            sp.paint(m, BODY, tag="ear")
    elif kind == "frill":
        for k in range(7):
            a = -math.pi + 0.35 + k * (math.pi - 0.7) / 6
            ln = Ln * (1.25 - 0.4 * abs(k - 3) / 3)
            bx, by = cx + math.cos(a) * hw * .75, hy0 + hh * .55 + math.sin(a) * hh * .45
            m = tube(arc_points(bx, by, a, ln, 0, 3), [w * 1.2, w * .9, .4, .3])
            sp.paint(m, MEM, tag="frill")
    elif kind == "mohawk":
        for k, hgt in ((0, 1.2), (-1, .8), (1, .8)):
            m = polygon([(cx + k * w * 2.2 - w * 1.2, hy0 + hh * .2), (cx + k * w * 2.2, hy0 - Ln * hgt * .8), (cx + k * w * 2.2 + w * 1.2, hy0 + hh * .2)])
            sp.paint(m, PLATE, tag="crest")
    elif kind == "antennae":
        for sg in (-1, 1):
            pts = arc_points(cx + sg * hw * .35, hy0 + hh * .12, up + sg * .45, Ln, -sg * .7, 6)
            sp.paint(tube(pts, [.9, .8, .7, .7, .7, .6, .5]), PLATE, outline=False, tag="horn")
            sp.glow(disk(pts[-1][0], pts[-1][1], max(1.2, 1.6 * s + .4)), GLOW)
    elif kind == "crown":
        n = 5
        for k in range(n):
            f = (k - (n - 1) / 2) / ((n - 1) / 2)
            xk = cx + f * hw * .8
            ht = Ln * (1.1 - 0.35 * abs(f))
            sp.paint(polygon([(xk - hw * .2, hy0 + hh * .22), (xk, hy0 - ht * .8), (xk + hw * .2, hy0 + hh * .22)]), PLATE, tag="crest")
    elif kind == "halo":
        ry = max(1.6, 2.1 * s)
        rx = hw * .62
        yy = hy0 - Ln * 0.5
        ring = ellipse(cx, yy, rx, ry) - ellipse(cx, yy, rx - 1.6, ry - 1.1)
        sp.glow(ring, GLOW)


def head_side(sp, g, T, L):
    kind = g["side"]
    if kind == "none":
        return
    S, s, cx = L.S, L.s, L.cx
    hw, hh, hyc = L.hw, L.hh, L.hyc
    w = max(1.0, 2.0 * s)
    for sg in (-1, 1):
        x0 = cx + sg * hw * .92
        if kind == "ear_fins":
            sp.paint(tube([(x0, hyc - hh * .15), (x0 + sg * hw * .5, hyc - hh * .22), (x0 + sg * hw * .8, hyc - hh * .5)], [w * 1.2, w * 1.9, .4]), MEM, tag="ear")
            sp.paint(tube([(x0, hyc + hh * .02), (x0 + sg * hw * .45, hyc + hh * .1), (x0 + sg * hw * .65, hyc - hh * .05)], [w, w * 1.3, .4]), MEM, tag="ear")
        elif kind == "cheek_spikes":
            sp.paint(tube([(x0, hyc + hh * .3), (x0 + sg * hw * .5, hyc + hh * .42), (x0 + sg * hw * .75, hyc + hh * .7)], [w * 1.2, w * .9, .3]), HORN, tag="horn")
        else:                                              # side_horns
            sp.paint(tube(arc_points(x0, hyc - hh * .3, 0 if sg > 0 else math.pi, hw * .9 * (0.8 + 0.4 * T["spike"]), -sg * .5, 5),
                          [w * 1.3, w, w * .7, .5, .3, .3]), HORN, tag="horn")


# ============================================================================
# ARMOUR / BODY DECORATION
# ============================================================================
def armour(sp, g, T, L, stage_pass):
    kind = g["armour"]
    if kind == "none" or T["armor"] < 0.5:
        return
    S, s, cx = L.S, L.s, L.cx
    if stage_pass == "body":
        if kind == "belly":
            m = ellipse(cx, L.ty0 + L.th * .66, thalf(L, .66) * .62, L.th * .3)
            sp.paint({p for p in m}, PLATE, outline=False, tag="belly")
        elif kind == "ribs":
            for k in range(3):
                t = .38 + .17 * k
                ww = thalf(L, t) * .85
                sp.paint({(x, int(L.ty0 + L.th * t)) for x in range(int(cx - ww), int(cx + ww) + 1) if abs(x + .5 - cx) <= ww}, PLATE, outline=False, tag="belly")
        elif kind == "chest_gem":
            gy_ = L.ty0 + L.th * .42
            r_ = max(2.0, 3.2 * s)
            sp.paint(polygon([(cx, gy_ - r_), (cx + r_ * .8, gy_), (cx, gy_ + r_), (cx - r_ * .8, gy_)]), PLATE, tag="gem")
            sp.glow(polygon([(cx, gy_ - r_ * .6), (cx + r_ * .45, gy_), (cx, gy_ + r_ * .6), (cx - r_ * .45, gy_)]), GLOW)
    elif stage_pass == "shoulders" and kind == "pauldrons":
        sx, sy = cx + thalf(L, .2) * .95, L.ty0 + L.th * .2
        r_ = max(2.2, 4.2 * s)
        for sg in (-1, 1):
            sp.paint(disk(cx + sg * (sx - cx), sy, r_), PLATE, tag="pauld")
            sp.paint(tube([(cx + sg * (sx - cx), sy - r_ * .6), (cx + sg * (sx - cx + r_ * .5), sy - r_ * (1.4 + .8 * T["spike"])),
                           (cx + sg * (sx - cx + r_ * .7), sy - r_ * (2.0 + 1.0 * T["spike"]))], [r_ * .5, r_ * .35, .3]), HORN, tag="horn")


# ============================================================================
# THE CREATURE
# ============================================================================
def traits_for(stage, hist, mood):
    """Stage + care history + live mood -> traits T that size and sharpen the parts.

    hist: {"happiness": 0..1, "pace": 0..1} recorded when it evolved into this stage.
      happiness  -> shine (vivid colours, aura) or dull / hunched when neglected
      pace       -> size, bulk and spikes
    """
    base = STAGE_BASE[stage]
    care, pace = hist["happiness"], hist["pace"]
    T = dict(base)
    T["stage"] = stage
    T["neglect"] = max(0.0, min(1.0, (0.5 - care) / 0.5))
    T["shine"] = max(0.0, min(1.0, (care - 0.55) / 0.45))
    T["hunch"] = T["neglect"] * 0.9
    T["bulk"] = 0.8 + 0.45 * pace
    T["spike"] = 0.15 + 0.85 * pace
    T["fill"] = base["fill"] * (0.8 + 0.2 * pace)
    T["horn"] = base["horn"] * (0.65 + 0.7 * T["spike"]) * (1 - 0.2 * T["hunch"])
    T["sad"] = mood["sad"]
    T["lid"] = 0.45 if (mood["sad"] or T["neglect"] > 0.6) else (0.2 if T["neglect"] > 0.25 else 0.0)
    return T


def build_creature(g, T):
    L = layout(g, T)
    S = L.S
    sp = Sprite(S)
    wings(sp, g, T, L)
    tail(sp, g, T, L)
    legs(sp, g, T, L)
    # torso
    sp.paint(body_mask(L.cx, L.ty0, L.th, L.tw / 2, L.tprof), BODY, tag="body")
    armour(sp, g, T, L, "body")
    arms(sp, g, T, L)
    armour(sp, g, T, L, "shoulders")
    head_top(sp, g, T, L)
    # head
    hm = body_mask(L.cx, L.hy0, L.hh, L.hw, L.hprof)
    head_side(sp, g, T, L)
    sp.paint(hm, BODY, tag="head")
    prof = lambda t: prof_w(L.hprof, t)
    el = F.eyes(sp, g, T, L.cx, L.hyc, L.hh / 2, L.hw, prof)
    F.brows(sp, g, T, el)
    F.mouth(sp, g, T, L.cx, L.hyc, L.hh / 2, L.hw, prof)
    F.nostrils(sp, g, L.cx, L.hyc, L.hh / 2)
    return sp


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
    """Pattern painted over the torso: stripes, spots, runes, chevrons, scales, circuit lines or freckles."""
    style = g["marking"]
    if style == "none":
        return
    body = [p for p, (m, pid) in sp.px.items() if m == BODY and sp.parts.get(pid, [0, 0, 0, 0, ""])[4] in ("body", "head")]
    if not body or T["S"] < 40:
        return
    bset = set(body)
    xs, ys = [p[0] for p in body], [p[1] for p in body]
    cxm = (min(xs) + max(xs)) / 2
    for (x, y) in body:
        if not all(((x + dx, y + dy) in bset) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            continue                                        # keep the outer rim clean
        if col.get((x, y)) not in ("B_L", "B_M", "B_D"):
            continue
        if style == "stripes" and (x - int(cxm) + y // 2) % 6 in (0, 1):
            col[(x, y)] = "B_D"
        elif style == "chevrons" and (y + abs(x - int(cxm))) % 6 == 0:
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
        elif style == "spots":
            if ((x // 3) * 5 + (y // 3) * 7) % 11 == 0 and x % 3 != 2 and y % 3 != 2:
                col[(x, y)] = "ACC_D"
        elif style == "freckles":
            if (x * 13 + y * 7) % 17 == 0:
                col[(x, y)] = "ACC"
