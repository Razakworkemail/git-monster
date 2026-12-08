"""Pixel helpers: turn simple geometry into sets of pixels ("masks").

A mask is a Python set of (x, y) integer pixel coordinates. The sprite code
paints masks with a material (body, horn, ...) and the shader does the rest.
Geometry is given in continuous pixel units: pixel (i, j) covers [i, i+1) x [j, j+1)
and is "on" when its centre is inside the shape.
"""
import math


# ---- curves ---------------------------------------------------------------
def curve_through(pts, per=8):
    """Smooth curve through points (Catmull-Rom), returned as many closely spaced points."""
    if len(pts) < 3:
        return [(pts[0][0] + (pts[-1][0] - pts[0][0]) * k / per, pts[0][1] + (pts[-1][1] - pts[0][1]) * k / per)
                for k in range(per + 1)]
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t +
                                    (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(pts[-1])
    return out


def arc_points(x, y, angle, length, curve, steps=6):
    """Points along an arc: start (x,y) heading `angle` (radians, 0 = right, -pi/2 = up), bending `curve` in total."""
    pts = [(x, y)]
    step = length / steps
    a = angle
    for _ in range(steps):
        a += curve / steps
        x += math.cos(a) * step
        y += math.sin(a) * step
        pts.append((x, y))
    return pts


def lerp(a, b, t):
    return a + (b - a) * t


# ---- masks -----------------------------------------------------------------
def disk(cx, cy, r):
    r = max(r, 0.55)
    m = set()
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                m.add((x, y))
    return m


def ellipse(cx, cy, rx, ry):
    m = set()
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            if ((x + 0.5 - cx) / max(rx, .5)) ** 2 + ((y + 0.5 - cy) / max(ry, .5)) ** 2 <= 1:
                m.add((x, y))
    return m


def polygon(pts):
    """Filled polygon (even-odd rule, sampled at pixel centres)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    m = set()
    N = len(pts)
    for y in range(int(min(ys)) - 1, int(max(ys)) + 2):
        for x in range(int(min(xs)) - 1, int(max(xs)) + 2):
            px, py = x + 0.5, y + 0.5
            inside = False
            j = N - 1
            for i in range(N):
                xi, yi, xj, yj = pts[i][0], pts[i][1], pts[j][0], pts[j][1]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
                    inside = not inside
                j = i
            if inside:
                m.add((x, y))
    return m


def tube(pts, widths, per=8):
    """A tapered tube along a centre-line: limbs, tails, horns, serpent bodies. widths = HALF-widths in pixels."""
    line = curve_through(pts, per)
    m = set()
    cnt = len(line)
    for i, (x, y) in enumerate(line):
        t = i / (cnt - 1) * (len(widths) - 1)
        a = min(int(t), len(widths) - 2)
        f = t - a
        m |= disk(x, y, widths[a] * (1 - f) + widths[a + 1] * f)
    return m


def line(p0, p1, r=0.5):
    return tube([p0, p1], [r, r], per=max(2, int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * 2)))


def mirror(mask, W):
    """Mirror a mask left<->right inside a sprite of width W."""
    return {(W - 1 - x, y) for x, y in mask}


def sym(mask, W):
    return mask | mirror(mask, W)


def dither(mask, phase=0):
    """Keep every other pixel (checkerboard): the classic pixel-art 'see-through' look."""
    return {(x, y) for x, y in mask if (x + y + phase) % 2 == 0}
