"""Pixel effects drawn around and over the sprite: aura, particles, grime, flies, speech bubble.

Everything is returned as {(x, y): colour} on the 64x64 canvas. Frame number (0-3) animates it.
"""
import math

from .rules import seeded_rng

GRIME = ["#4a321c", "#6b4a2b"]
FLY, FLYWING = "#101018", "#e8e8f0"
STINK = "#8bc34a"
TEAR = "#8fd3ff"
RED, WHITE = "#ff4d4d", "#ffffff"

BUBBLE = [   # 11 x 11 speech bubble with a red "!" (. = empty, o = outline, w = white, r = red)
    "..ooooooo..",
    ".owwwrwwwo.",
    "owwwwrwwwwo",
    "owwwwrwwwwo",
    "owwwwrwwwwo",
    "owwwwrwwwwo",
    "owwwwwwwwwo",
    "owwwwrwwwwo",
    ".owwwwwwwo.",
    "..oooowoo..",
    "......oo...",
]


def silhouette_ring(solid, lo, hi):
    """Pixels whose distance (in king's moves) from the sprite is between lo and hi."""
    ring = set()
    for x, y in solid:
        for dx in range(-hi, hi + 1):
            for dy in range(-hi, hi + 1):
                d = max(abs(dx), abs(dy))
                if lo <= d <= hi:
                    ring.add((x + dx, y + dy))
    return ring - solid


def _mixc(a, b, t):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(ca[i] + (cb[i] - ca[i]) * t) for i in range(3))


BG = "#2a2852"


def aura(g, pal, solid, powered, shine, frame, stage, size=64):
    """A subtle glow hugging the outline (only when the monster is happy) plus a few particles.

    ring 1 = a solid, dim glow line just outside the dark outline; ring 2 = a faint checkerboard.
    The ring breathes (frames 1 and 3 add ring 2). Particles are few and stay close to the body.
    """
    out = {}
    if not powered or stage == 0:
        return out
    strength = 0.5 + 0.35 * shine
    c1 = _mixc(pal["GLOW"], BG, 1 - 0.27 * strength)
    c2 = _mixc(pal["GLOW"], BG, 1 - 0.15 * strength)
    r2 = silhouette_ring(solid, 2, 2)
    r3 = silhouette_ring(solid, 3, 3)
    for (x, y) in r2:
        if 0 <= x < size and 0 <= y < size:
            out[(x, y)] = c1
    if frame in (1, 3):
        for (x, y) in r3:
            if 0 <= x < size and 0 <= y < size and (x + y) % 2 == 0 and (x, y) not in out:
                out[(x, y)] = c2
    # a few particles (kind comes from the seed: sparkle, ember, bubble, mote or shard)
    rng = seeded_rng(g["seed"], "aura")
    xs = [p[0] for p in solid]
    ys = [p[1] for p in solid]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    n = 2 + (1 if shine > 0.5 else 0)
    kind = g["fx"]
    for i in range(n):
        side = rng.choice([-1, 1])
        px = (x0 - 3 - rng.random() * 3) if side < 0 else (x1 + 3 + rng.random() * 3)
        py = rng.uniform(y0 + (y1 - y0) * .05, y0 + (y1 - y0) * .75)
        ph = (frame + i) % 4
        col = pal["HI"] if i % 2 else pal["GLOW"]
        if kind == "sparkle":
            if ph != 3:
                cx_, cy_ = int(px), int(py)
                out[(cx_, cy_)] = pal["HI"]
                if ph == 1:
                    for q in ((cx_ - 1, cy_), (cx_ + 1, cy_), (cx_, cy_ - 1), (cx_, cy_ + 1)):
                        out[q] = col
        elif kind == "ember":
            out[(int(px), int(py - ph * 2))] = col
            out[(int(px), int(py - ph * 2) - 1)] = pal["ACC"]
        elif kind == "bubble":
            bx, by = int(px), int(py - ph * 2)
            for q in ((bx, by - 1), (bx - 1, by), (bx + 1, by), (bx, by + 1)):
                out[q] = _mixc(col, BG, .35)
        elif kind == "mote":
            mx = int(px + math.sin((frame + i) * 1.6) * 1.5)
            out[(mx, int(py - ph))] = pal["ACC"]
            out[(mx + 1, int(py - ph))] = pal["ACC_D"]
        else:                                              # shard: a tiny diamond
            cx_, cy_ = int(px), int(py - ph % 2)
            for q in ((cx_, cy_ - 1), (cx_ - 1, cy_), (cx_, cy_), (cx_ + 1, cy_), (cx_, cy_ + 1)):
                out[q] = col if q == (cx_, cy_) else pal["ACC_D"]
    return {p: c for p, c in out.items() if 0 <= p[0] < size and 0 <= p[1] < size and p not in solid}


def shadow(cx, gy, rx, frame):
    """A dithered dark ellipse under the feet."""
    out = {}
    for x in range(int(cx - rx), int(cx + rx) + 1):
        for dy in (0, 1):
            if ((x - cx) / rx) ** 2 + (dy / 1.6) ** 2 <= 1 and (x + dy) % 2 == 0:
                out[(x, gy + dy)] = "#05050c"
    return out


def grime(solid, amount, seed):
    """Brown pixel splotches on the body. amount 0..1."""
    out = {}
    if amount <= 0:
        return out
    rng = seeded_rng(seed, "grime")
    pts = sorted(solid)
    k = int(6 + 16 * amount)
    for i in range(k):
        x, y = pts[rng.randrange(len(pts))]
        col = GRIME[i % 2]
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)) if i % 3 else ((0, 0), (1, 0), (1, 1), (2, 1), (2, 0)):
            if (x + dx, y + dy) in solid:
                out[(x + dx, y + dy)] = col
    return out


def flies(cx, top, frame, amount, size=64):
    out = {}
    if amount <= 0:
        return out
    for i in range(2 if amount < .6 else 3):
        a = (frame + i * 2) * math.pi / 2
        x = int(cx + math.cos(a + i) * (10 + i * 3))
        y = int(top + 4 + math.sin(a + i) * 4 + i * 6)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):             # 2x2 black body
            out[(x + dx, y + dy)] = FLY
        wing = FLYWING if frame % 2 == 0 else "#9aa0c8"
        out[(x - 1, y - 1)] = wing
        out[(x + 2, y - 1)] = wing
    # stink lines above the head
    for k in (-3, 3):
        for j in range(5):
            out[(int(cx + k + (1 if (j + frame) % 2 else 0)), int(top - 3 - j))] = STINK
    return {p: c for p, c in out.items() if 0 <= p[0] < size and 0 <= p[1] < size}


def hungry_bubble(x, y, frame):
    """Pixel speech bubble with '!' (bounces by 1px)."""
    out = {}
    dy = 1 if frame % 2 else 0
    cols = {"o": "#10101c", "w": WHITE, "r": RED}
    for j, row in enumerate(BUBBLE):
        for i, ch in enumerate(row):
            if ch in cols:
                out[(x + i, y + j + dy)] = cols[ch]
    return out


def tears(eye_pixels, frame):
    out = {}
    pts = sorted(eye_pixels)
    if pts:
        x, y = pts[0]
        out[(x, y + 2 + (frame % 2))] = TEAR
        out[(x, y + 3 + (frame % 2))] = TEAR
    return out
