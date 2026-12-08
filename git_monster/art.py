"""Pixel-art rendering: monster sprite, animated SVG, PNG/GIF export and the status card.

  compose(state, frame)  -> {(x, y): '#rrggbb'} on a 64x64 canvas (4 animation frames)
  monster_svg(state)     -> crisp pixel SVG with a 4-frame idle animation (bob + blink)
  card_svg(state)        -> 560x300 status card (dark, neon-edged, collector-card style)
  save_png / save_gif    -> optional exports (need Pillow)
"""
from html import escape

from . import config as C, effects as fx
from .creature import STAGE_GRID, apply_markings, build_creature, build_egg, traits_for
from .forms import FORMS
from .genome import make_genome as _make_genome
from .rules import form_of, mood, stage_report

CANVAS = 64


def make_genome(seed):
    return _make_genome(seed)


def genome_of(state):
    """The seed's genome. (`state['override']` lets tests force specific parts.)"""
    g = _make_genome(state["seed"])
    g.update(state.get("override", {}))
    return g
_cache = {}


def hex_to_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def rgb_hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c)


def mix(a, b, t):
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_hex([ra[i] + (rb[i] - ra[i]) * t for i in range(3)])


def archetype_palette(pal, arch):
    """Nudge the seeded palette toward the archetype: shadow = darker, radiant = brighter."""
    p = dict(pal)
    if arch == "shadow":
        for k in ("B_D", "B_M", "B_L"):
            p[k] = mix(p[k], "#0b0b18", 0.35)
    elif arch == "radiant":
        for k in ("B_M", "B_L"):
            p[k] = mix(p[k], "#fff4d0", 0.18)
    elif arch == "aquatic":
        for k in ("B_D", "B_M"):
            p[k] = mix(p[k], "#0b3a5c", 0.22)
    return p


def mood_palette(pal, md):
    """Low energy: everything duller and darker, the glow fades to an ember."""
    p = dict(pal)
    if md["sad"]:
        for k in p:
            gray = sum(hex_to_rgb(p[k])) / 3
            p[k] = mix(p[k], rgb_hex((gray, gray, gray * 1.05)), 0.5)
            p[k] = mix(p[k], "#101018", 0.15)
        p["GLOW"] = mix(p["GLOW"], p["B_D"], 0.55)
        p["HI"] = mix(p["HI"], p["B_D"], 0.5)
    return p


def history(state):
    """Happiness and pace recorded at each evolution: they shape how the monster looks (deterministic)."""
    out = {}
    for i, e in enumerate(state.get("evolutions", [])):
        out[i + 1] = {"happiness": e["happiness"], "pace": e["pace"]}
    return out


def traits(state, md):
    stage = state["stage"]
    fid = form_of(state)
    look = FORMS[fid]["look"]
    hist = history(state).get(stage, {"happiness": 0.6, "pace": 0.6})
    return traits_for(stage, look, hist, md)


def sprite_pixels(state, md, frame):
    """The shaded sprite as {(x,y): palette key}, plus the blink/eye pixel set and grid size."""
    g = genome_of(state)
    stage = state["stage"]
    if stage == 0:
        frac = state["growth"] / C.GROWTH_AT[1]
        sp = build_egg(g, frac)
        col = sp.shade(g)
    else:
        key = (state["seed"], str(state.get("override")), stage, form_of(state), md["sad"], tuple(sorted(history(state).get(stage, {}).items())))
        if key not in _cache:
            T = traits(state, md)
            sp = build_creature(g, T)
            col = sp.shade(g)
            apply_markings(sp, col, g, T)
            _cache[key] = (sp, col, T)
        sp, col, T = _cache[key]
    return sp, col


def compose(state, frame=0):
    """Draw one animation frame on the 64x64 canvas. Returns ({(x,y): '#hex'}, sprite info dict)."""
    md = mood(state)
    g = genome_of(state)
    fid_ = form_of(state)
    pal = mood_palette(archetype_palette(g["pal"], FORMS[fid_]["look"]["arch"]) if fid_ else g["pal"], md)
    sp, col = sprite_pixels(state, md, frame)
    S = sp.W
    ox, oy = (CANVAS - S) // 2, CANVAS - S - 2
    bob = 1 if frame in (1, 3) else 0
    blink = frame == 3
    stage = state["stage"]
    st = state["stats"]
    solid = {(x + ox, y + oy + bob) for (x, y), k in col.items() if k != "OUT"}
    canvas = {}
    # ground shadow (does not bob)
    canvas.update(fx.shadow(CANVAS / 2, CANVAS - 3, max(5, S * 0.32), frame))
    # aura: stronger for adults and happy monsters; the egg gets a faint glow
    if md["sad"]:
        level = 0.0
    else:
        level = (0.2 + 0.25 * stage) * (0.4 + 0.8 * st["happiness"] / 100)
        if md["hungry"] or md["dirty"]:
            level *= 0.5
    T = {"arch": "radiant"} if stage == 0 else traits(state, md)
    canvas.update(fx.aura(g, T, solid, level, frame, powered=md['happy'] and not (md['hungry'] or md['dirty'])))
    # the sprite itself
    for (x, y), k in col.items():
        c = pal[k]
        if blink and (x, y) in sp.eyes:
            c = pal["B_D"]
        canvas[(x + ox, y + oy + bob)] = c
    top = min(p[1] for p in solid)
    cxm = sum(p[0] for p in solid) / len(solid)
    if md["dirty"]:
        amount = (35 - st["cleanliness"]) / 35 * 0.7 + 0.3
        for p, c in fx.grime(solid, amount, state["seed"]).items():
            canvas[p] = c
        canvas.update(fx.flies(cxm, top, frame, amount))
    if md["sad"] and stage > 0:
        canvas.update(fx.tears({(x + ox, y + oy + bob) for x, y in sp.eyes}, frame))
    if md["hungry"] and frame in (0, 1, 2) or (md["hungry"] and frame == 3):
        canvas.update(fx.hungry_bubble(min(CANVAS - 12, int(cxm + S * 0.22)), max(0, top - 9 if stage else top - 10), frame))
    return canvas, {"pal": pal}


# ---- SVG output ------------------------------------------------------------
def rects(pixels, scale=1, ox=0, oy=0):
    """Merge horizontal runs of the same colour into <rect>s (keeps the SVG small and crisp)."""
    rows = {}
    for (x, y), c in pixels.items():
        rows.setdefault(y, {})[x] = c
    out = []
    for y in sorted(rows):
        xs = sorted(rows[y])
        i = 0
        while i < len(xs):
            j = i
            while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1 and rows[y][xs[j + 1]] == rows[y][xs[i]]:
                j += 1
            out.append(f'<rect x="{ox + xs[i] * scale}" y="{oy + y * scale}" width="{(j - i + 1) * scale}" height="{scale}" fill="{rows[y][xs[i]]}"/>')
            i = j + 1
    return "".join(out)


ANIM_CSS = ("<style>.fr{animation:show 1.2s infinite;opacity:0}"
            ".f1{animation-delay:.3s}.f2{animation-delay:.6s}.f3{animation-delay:.9s}.f0{opacity:1}"
            "@keyframes show{0%{opacity:1}24.9%{opacity:1}25%{opacity:0}100%{opacity:0}}</style>")


def animation_frames(state):
    return [compose(state, f)[0] for f in range(4)]


def frame_groups(frames, bg=None):
    """4 stacked frames; CSS shows them one at a time (a 4-step idle loop)."""
    out = ""
    for i, px in enumerate(frames):
        out += f'<g class="fr f{i}">{rects(px)}</g>'
    return out


def monster_svg(state, size=256):
    frames = animation_frames(state)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS} {CANVAS}" width="{size}" height="{size}" '
            f'shape-rendering="crispEdges">{ANIM_CSS}{frame_groups(frames)}</svg>')


def save_png(state, path, scale=8, bg="#26244d"):
    from PIL import Image
    px, _ = compose(state, 0)
    im = Image.new("RGB", (CANVAS * scale, CANVAS * scale), hex_to_rgb(bg))
    put = im.load()
    for (x, y), c in px.items():
        rgb = hex_to_rgb(c)
        for dx in range(scale):
            for dy in range(scale):
                put[x * scale + dx, y * scale + dy] = rgb
    im.save(path)


def save_gif(state, path, scale=8, bg="#26244d"):
    from PIL import Image
    frames = []
    for f in range(4):
        px, _ = compose(state, f)
        im = Image.new("RGB", (CANVAS * scale, CANVAS * scale), hex_to_rgb(bg))
        put = im.load()
        for (x, y), c in px.items():
            rgb = hex_to_rgb(c)
            for dx in range(scale):
                for dy in range(scale):
                    put[x * scale + dx, y * scale + dy] = rgb
        frames.append(im)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=300, loop=0)


# ---- status card -------------------------------------------------------------
def _seg_bar(x, y, value, good_high=True, glow="#0ff"):
    """Ten blocky segments: pixel-style stat bar."""
    ok = value >= 60 if good_high else value <= 40
    bad = value <= 30 if good_high else value >= 70
    col = "#4cff8a" if ok else ("#ff5560" if bad else "#ffc83d")
    out = ""
    on = int(round(value / 10))
    for i in range(10):
        out += f'<rect x="{x + i * 17}" y="{y}" width="14" height="9" fill="{col if i < on else "#1d1d38"}"/>'
    return out


def _stars(seed, color):
    """A few dim pixel stars for the sprite panel background (64x64 units)."""
    from .rules import seeded_rng
    rng = seeded_rng(seed, "stars")
    return "".join(f'<rect x="{int(rng.uniform(1, 63))}" y="{int(rng.uniform(1, 40))}" width="1" height="1" '
                   f'fill="{color}" opacity="{rng.choice([.3, .5, .8])}"/>' for _ in range(16))


def card_svg(state, caption=""):
    g = genome_of(state)
    pal = g["pal"]
    s = state["stats"]
    stage = state["stage"]
    fid = form_of(state)
    form_name = FORMS[fid]["name"] if fid else "Runic Egg"
    arch = FORMS[fid]["look"]["arch"].upper() if fid else "UNHATCHED"
    frames = [compose(state, f)[0] for f in range(4)]
    sprite = (f'<svg x="16" y="22" width="256" height="256" viewBox="0 0 64 64" shape-rendering="crispEdges">'
              f'<rect width="64" height="64" fill="#2a2852"/><rect y="40" width="64" height="24" fill="#26244b"/>'
              f'<rect y="52" width="64" height="12" fill="#222045"/>{_stars(state["seed"], pal["ACC"])}'
              f'<rect y="61" width="64" height="3" fill="#1a1838"/>{ANIM_CSS}{frame_groups(frames)}</svg>')
    if stage < len(C.STAGES) - 1:
        nxt, cur = C.GROWTH_AT[stage + 1], C.GROWTH_AT[stage]
        prog = max(0.0, min(1.0, (state["growth"] - cur) / (nxt - cur)))
        glabel = f'GROWTH {state["growth"]:.0f}/{nxt}'
    else:
        prog, glabel = 1.0, f'GROWTH {state["growth"]:.0f} MAX'
    glow = pal["GLOW"]
    lineage = " > ".join(["EGG"] + [FORMS[f]["name"].upper() for f in state["lineage"]])
    if len(lineage) > 40:                 # keep it inside the card
        lineage = lineage[6:]
    cap = f'<text x="296" y="274" font-size="11" fill="#ffd166" font-weight="700">{escape(caption)}</text>' if caption else ""
    mono = 'font-family="\'Courier New\',Courier,monospace" font-weight="700"'
    lbl = lambda y, t: f'<text x="296" y="{y}" font-size="11" fill="#9aa0d8" {mono}>{t}</text>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 580 300" width="580" height="300" {mono}>'
        f'<rect width="580" height="300" fill="#07070f"/>'
        # stepped neon frame
        f'<rect x="2" y="6" width="576" height="288" fill="none" stroke="{glow}" stroke-width="3" opacity=".9"/>'
        f'<rect x="6" y="2" width="568" height="296" fill="none" stroke="{glow}" stroke-width="3" opacity=".9"/>'
        f'<rect x="10" y="10" width="560" height="280" fill="#0b0b1a"/>'
        f'<rect x="12" y="18" width="264" height="264" fill="{glow}" opacity=".18"/>'
        + sprite +
        f'<text x="296" y="42" font-size="24" fill="#ffffff">{escape(state["name"].upper())}</text>'
        f'<text x="296" y="62" font-size="13" fill="{glow}">{escape(form_name.upper())}</text>'
        f'<rect x="296" y="70" width="{40 + len(arch) * 8}" height="15" fill="{pal["ACC_D"]}"/>'
        f'<text x="302" y="82" font-size="11" fill="#ffffff">{arch}  ·  {C.STAGES[stage].upper()}</text>'
        + lbl(112, f'HAPPINESS {s["happiness"]:.0f}') + _seg_bar(296, 118, s["happiness"])
        + lbl(150, f'HUNGER {s["hunger"]:.0f}  (LOW IS GOOD)') + _seg_bar(296, 156, s["hunger"], False)
        + lbl(188, f'CLEANLINESS {s["cleanliness"]:.0f}') + _seg_bar(296, 194, s["cleanliness"])
        + lbl(226, glabel)
        + f'<rect x="296" y="232" width="170" height="9" fill="#1d1d38"/><rect x="296" y="232" width="{max(.1, 170 * prog):.0f}" height="9" fill="{pal["ACC"]}"/>'
        + f'<text x="296" y="262" font-size="10" fill="#6c72b0">{escape(lineage)}</text>'
        + f'<text x="480" y="108" font-size="10" fill="#6c72b0" text-anchor="end"></text>'
        + cap
        + '<text x="566" y="288" font-size="9" fill="#4a4f88" text-anchor="end">git-monster · inspired by git-bonsai</text>'
        '</svg>'
    )
