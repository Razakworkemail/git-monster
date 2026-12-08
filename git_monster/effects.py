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


def aura(g, T, solid, level, frame, size=64, powered=False):
    """Glowing pixel aura. `level` 0..1 = how powered-up the monster is (happiness x stage)."""
    out = {}
    if level <= 0.05:
        return out
    pal = g["pal"]
    rng = seeded_rng(g["seed"], "aura")
    if powered:                                        # happy: a dithered glow hugging the silhouette
        near = silhouette_ring(solid, 2, 2)
        for (x, y) in near:
            if 0 <= x < size and 0 <= y < size and (x + (frame // 2)) % 2 == 0 and y % 2 == 0:
                out[(x, y)] = pal["ACC_D"] if level < 0.7 else pal["GLOW"]
    xs = [p[0] for p in solid]
    ys = [p[1] for p in solid]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    n = int(2 + 5 * level)
    arch = T["arch"]
    for i in range(n):
        px = rng.uniform(x0 - 5, x1 + 5)
        py = rng.uniform(y0 - 4, y1)
        ph = (frame + i) % 4
        col = pal["GLOW"] if i % 2 else pal["ACC"]
        if arch == "radiant":                          # twinkling four-point stars
            if ph in (0, 1, 2):
                cx, cy = int(px), int(py)
                pts = [(cx, cy)] + ([(cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)] if ph == 1 else [])
                for q in pts:
                    out[q] = pal["HI"] if q == (cx, cy) else col
        elif arch == "wild":                           # embers rising
            for k in range(2):
                out[(int(px), int(py - ph * 2) - k * 5)] = col
        elif arch == "shadow":                         # drifting dark-violet motes
            out[(int(px + math.sin((frame + i) * 1.6) * 1.5), int(py - ph))] = pal["ACC_D"]
            out[(int(px + math.sin((frame + i) * 1.6) * 1.5) + 1, int(py - ph))] = pal["B_D"]
        else:                                          # aquatic: little rising bubbles
            bx, by = int(px), int(py - ph * 2)
            for q in ((bx, by - 1), (bx - 1, by), (bx + 1, by), (bx, by + 1)):
                out[q] = col
    return {p: c for p, c in out.items() if 0 <= p[0] < size and 0 <= p[1] < size}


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
