"""A tiny pixel-art sprite engine: paint masks, auto-outline, auto-shade, export.

How a sprite is made
  1. Parts (body, head, horns, wings...) are drawn as masks and PAINTED with a material.
  2. Painting a part also draws a 1-pixel dark OUTLINE around it, so overlapping
     parts get the neat dark separating lines you see in game sprites.
  3. shade() then picks light / base / dark for every pixel: light on top-left edges,
     dark on bottom-right edges and underneath (with dithering), like pixel artists do.
  4. Glow pixels (eyes, runes, energy) are never shaded: they stay bright.
"""
# materials
BODY, PLATE, HORN, MEM, GLOW, ACC, HI, OUT, FAR, GHOST = ("BODY", "PLATE", "HORN", "MEM", "GLOW", "ACC",
                                                         "HI", "OUT", "FAR", "GHOST")
SHADED = {BODY, PLATE, HORN, MEM, FAR}


HORN_RAMPS = {"bone": ("ACC", "ACC", "ACC_D"), "glow": ("HI", "GLOW", "ACC_D"), "dark": ("B_M", "B_D", "OUT")}
RAMPS = {
    BODY: ("B_L", "B_M", "B_D"),
    PLATE: ("ACC", "ACC_D", "B_D"),
    MEM: ("ACC", "ACC_D", "B_D"),
    FAR: ("B_D", "B_D", "B_D"),
}


def ramps(g):
    """material -> (light, base, dark) palette keys. This is where the 'limited palette' is spent."""
    r = dict(RAMPS)
    r[HORN] = HORN_RAMPS[g["horn_tone"]]
    return r


class Sprite:
    def __init__(self, W, H=None):
        self.W, self.H = W, H or W
        self.px = {}                 # (x, y) -> (material, part id)
        self.parts = {}              # part id -> [x0, y0, x1, y1]
        self.eyes = set()            # pixels that blink
        self._pid = 0

    def inb(self, x, y):
        return 0 <= x < self.W and 0 <= y < self.H

    def paint(self, mask, mat, outline=True, tag="body"):
        """Paint a mask with a material, with an optional dark outline ring around it."""
        mask = {p for p in mask if self.inb(*p)}
        if not mask:
            return
        if outline:
            ring = set()
            for x, y in mask:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if q not in mask and self.inb(*q):
                        ring.add(q)
            for q in ring:
                self.px[q] = (OUT, -1)
        self._pid += 1
        xs, ys = [p[0] for p in mask], [p[1] for p in mask]
        self.parts[self._pid] = [min(xs), min(ys), max(xs), max(ys), tag]
        for p in mask:
            self.px[p] = (mat, self._pid)

    def glow(self, mask, mat=GLOW):
        """Unshaded bright pixels (eyes, runes, gems). Not outlined."""
        for p in mask:
            if self.inb(*p):
                self.px[p] = (mat, -2)

    def eye_pixels(self, mask, hot=None):
        for p in mask:
            if self.inb(*p):
                self.px[p] = (GLOW, -2)
                self.eyes.add(p)
        if hot and self.inb(*hot):
            self.px[hot] = (HI, -2)
            self.eyes.add(hot)

    # ---- shading --------------------------------------------------------
    def _solid(self, x, y):
        v = self.px.get((x, y))
        return v is not None and v[0] != OUT

    def shade(self, g):
        """Return {(x,y): palette key}. Light from the top-left, shadow bottom-right and underneath."""
        R = ramps(g)
        out = {}
        for (x, y), (mat, pid) in self.px.items():
            if mat in SHADED:
                L, M, D = R[mat]
                up, left = self._solid(x, y - 1), self._solid(x - 1, y)
                down, right = self._solid(x, y + 1), self._solid(x + 1, y)
                a = not up or not left            # lit edge (top / left)
                b = not down or not right         # shadowed edge (bottom / right)
                if mat == FAR:
                    out[(x, y)] = M
                    continue
                part = self.parts.get(pid)
                h = w = 0
                if part:
                    x0, y0, x1, y1, _ = part
                    h, w = y1 - y0 + 1, x1 - x0 + 1
                    t, u = (y - y0 + .5) / h, (x - x0 + .5) / w
                else:
                    t = u = .5
                if a and not b:
                    k = L
                elif b and not a:
                    k = D
                elif h >= 5 and (t > 0.78 or (t > 0.62 and (x + y) % 2 == 0)):
                    k = D                          # underside, dithered into the mid-tone
                elif h >= 5 and t < 0.3 and u < 0.5 and not (a and b):
                    k = L                          # soft highlight blob, top-left
                else:
                    k = M
                out[(x, y)] = k
            elif mat == GHOST:
                out[(x, y)] = "ACC_D"
            else:
                out[(x, y)] = mat if mat in ("OUT", "GLOW", "ACC", "HI") else "OUT"
        return out
