"""The monster's DNA: everything about its look that comes from the SEED.

Like git-bonsai, the seed (your GitHub username) is the one thing you can't change.
It decides:
  * the colours: a hue, a contrasting accent and a neon glow colour
  * the body plan (biped / beast / serpent / wisp)
  * the signature parts: head, horns, wings, tail, eyes, markings
  * its proportions and its name
These stay the same through every evolution, so each stage looks like a
younger / older version of the same creature (family resemblance).

What changes between stages is how BIG and FIERCE those parts are (see creature.py).
Same seed -> same genome, always (we use sha256, never Python's random hash()).
"""
import colorsys

from .rules import seeded_rng

PLANS = ["biped", "biped", "beast", "beast", "serpent", "wisp"]     # (listed twice = more common)
HEADS = ["wedge", "skull", "snout", "crown"]
HORNS = ["swept", "ram", "antler", "spear", "crown", "blade"]
WINGS = ["bat", "blade", "ghost", "fin"]
TAILS = ["whip", "blade", "fan", "flame", "scorpion", "club"]
EYES = ["slit", "visor", "cyclops", "triple"]
MARKINGS = ["runes", "stripes", "circuit", "scales", "chevrons"]

# Name pieces: a start, an optional middle and an ending, glued together.
N_START = ["Vex", "Zar", "Kyr", "Nyx", "Mor", "Syl", "Thal", "Ash", "Dra", "Ish", "Vor", "Kael", "Xan",
           "Ryn", "Orv", "Zeph", "Lyr", "Bael", "Cyn", "Tor", "Rav", "Eld", "Sol", "Umb"]
N_MID = ["", "", "a", "o", "i", "ra", "ve", "ko", "zu", "ni"]
N_END = ["ax", "ara", "on", "ith", "yx", "ael", "ora", "ex", "is", "ak", "ur", "ia", "oth", "yn", "essa", "iel"]


def hls_hex(h, l, s):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def make_name(seed):
    rng = seeded_rng(seed, "monster-name")
    return rng.choice(N_START) + rng.choice(N_MID) + rng.choice(N_END)


def make_genome(seed):
    """Build the full genome dict for a seed. Pure function: same seed, same result."""
    rng = seeded_rng(seed, "genome")
    hue = rng.random() * 360
    accent = (hue + rng.choice([140, 160, 180, 200, 220])) % 360       # contrasting accent
    glow = (accent + rng.uniform(-18, 18)) % 360                       # neon glow
    horn_tone = rng.choice(["bone", "glow", "dark"])
    # A small, limited palette like a real sprite: 3 body shades (hue-shifted: shadows lean
    # cooler, highlights lean warmer), 2 accent shades, 1 neon glow, 1 outline, 1 white-hot spot.
    pal = {
        "OUT": hls_hex(hue + 12, 0.07, 0.40),
        "B_D": hls_hex(hue - 16, 0.24, 0.42),
        "B_M": hls_hex(hue, 0.40, 0.48),
        "B_L": hls_hex(hue + 16, 0.62, 0.55),
        "ACC": hls_hex(accent, 0.74, 0.75),
        "ACC_D": hls_hex(accent, 0.42, 0.60),
        "GLOW": hls_hex(glow, 0.58, 1.0),
        "HI": hls_hex(glow, 0.93, 0.9),
    }
    return {
        "seed": seed,
        "hue": hue, "pal": pal,
        "plan": rng.choice(PLANS),
        "head": rng.choice(HEADS),
        "horns": rng.choice(HORNS),
        "horn_tone": horn_tone,
        "wings": rng.choice(WINGS),
        "tail": rng.choice(TAILS),
        "eyes": rng.choice(EYES),
        "marking": rng.choice(MARKINGS),
        # proportions: small seeded wobbles so two monsters with the same parts still differ
        "head_j": rng.uniform(0.95, 1.2), "limb_j": rng.uniform(0.9, 1.15),
        "wing_j": rng.uniform(0.8, 1.1), "wing_tilt": rng.uniform(0.5, 1.15), "horn_j": rng.uniform(0.85, 1.25),
        "tail_j": rng.uniform(0.9, 1.25),
        "spike_n": rng.choice([3, 4, 5, 6]),
        "egg_runes": [[(rng.uniform(-1, 1), rng.uniform(-1, 1)) for _ in range(rng.choice([3, 4, 5]))]
                      for _ in range(rng.choice([2, 3, 3, 4]))],
        "name": make_name(seed),
    }
