"""The monster's DNA: everything about its look that comes from the SEED.

There are no hand-designed monsters. Like git-bonsai, the seed (your GitHub username)
rolls a long list of independent traits ("axes") and the creature generator assembles
whatever comes out: body shape, head shape, face, horns, arms, legs, wings, tail, markings,
colours... Only the EGG is hand-drawn.

    torso x head x eyes x mouth x top x arms x legs x wings x tail x armour x marking
    x palette harmony x proportions   ->  millions of combinations

Same seed -> same genome, always (sha256, never Python's randomised hash()).
The genome never changes while the monster grows. Care only pushes *traits* on top
(size, bulk, spikes, brightness, posture, grime), see creature.traits_for().
"""
import colorsys

from .rules import seeded_rng

TORSOS = ["egg", "barrel", "vtaper", "pear", "slim", "diamond", "blob", "bell"]
HEADS = ["round", "square", "wedge", "oval", "skull", "bucket", "pointy", "toad"]
EYE_COUNTS = [1, 2, 2, 2, 2, 3, 4]
EYE_STYLES = ["angry", "angry", "slit", "slit", "orb", "hollow", "visor", "round"]
MOUTHS = ["none", "fangs", "grin", "maw", "beak", "tusks", "mandibles", "smirk"]
TOPS = ["none", "horns", "ram", "antlers", "unicorn", "cat_ears", "long_ears", "frill", "mohawk", "antennae", "crown", "halo"]
SIDES = ["none", "none", "ear_fins", "cheek_spikes", "side_horns"]
ARMS = ["none", "stub", "claw", "blade", "fist", "tentacle", "four", "raised"]
LEGS = ["stub2", "long2", "spider4", "tentacles", "coil", "float", "golem", "digit2"]
WINGS = ["none", "none", "bat", "blade", "butterfly", "ghost", "fins"]
TAILS = ["none", "whip", "spade", "flame", "club", "fan", "scorpion"]
ARMOURS = ["none", "none", "pauldrons", "chest_gem", "ribs", "belly"]
MARKINGS = ["none", "stripes", "spots", "runes", "chevrons", "scales", "circuit", "freckles"]
HARMONIES = ["analogous", "complement", "triad", "split", "mono"]
FX = ["sparkle", "ember", "bubble", "mote", "shard"]
HORN_TONES = ["bone", "glow", "dark"]

# Name pieces: a start, an optional middle and an ending, glued together.
N_START = ["Vex", "Zar", "Kyr", "Nyx", "Mor", "Syl", "Thal", "Ash", "Dra", "Ish", "Vor", "Kael", "Xan",
           "Ryn", "Orv", "Zeph", "Lyr", "Bael", "Cyn", "Tor", "Rav", "Eld", "Sol", "Umb", "Gri", "Pyr",
           "Quo", "Fen", "Hex", "Jax", "Lum", "Skor"]
N_MID = ["", "", "a", "o", "i", "ra", "ve", "ko", "zu", "ni", "lo", "mi"]
N_END = ["ax", "ara", "on", "ith", "yx", "ael", "ora", "ex", "is", "ak", "ur", "ia", "oth", "yn", "essa", "iel",
         "ox", "ek", "umi", "aro"]

# A random title per stage. The adjective follows how well it was looked after (see title_for).
T_ADJ = {
    "high": ["Radiant", "Gleaming", "Blazing", "Regal", "Gilded", "Shining", "Fierce", "Storm-crowned"],
    "mid": ["Wild", "Restless", "Cunning", "Feral", "Stormborn", "Hungry", "Wandering", "Iron"],
    "low": ["Gloom", "Hollow", "Wretched", "Grim", "Forsaken", "Ashen", "Dusk", "Rust"],
}
T_NOUN = {
    1: ["Hatchling", "Whelp", "Sparkling", "Spawnling", "Cub", "Imp"],
    2: ["Stalker", "Prowler", "Raider", "Drifter", "Fang", "Brawler"],
    3: ["Sovereign", "Warden", "Devourer", "Overlord", "Harbinger", "Colossus", "Wraith", "Oracle", "Reaver", "Sentinel"],
}


def hls_hex(h, l, s):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s)))
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def make_name(seed):
    rng = seeded_rng(seed, "monster-name")
    return rng.choice(N_START) + rng.choice(N_MID) + rng.choice(N_END)


def title_for(seed, stage, happiness=0.6):
    """'Gloom Stalker', 'Radiant Sovereign'... random from the seed + stage, tinted by care."""
    if stage <= 0:
        return "Runic Egg"
    band = "high" if happiness >= 0.65 else ("mid" if happiness >= 0.4 else "low")
    rng = seeded_rng(seed, f"title{stage}")
    return f"{rng.choice(T_ADJ[band])} {rng.choice(T_NOUN[stage])}"


def make_genome(seed):
    """Roll every axis for a seed. Pure function: same seed, same result."""
    rng = seeded_rng(seed, "genome")
    r = rng
    hue = r.random() * 360
    harmony = r.choice(HARMONIES)
    off = {"analogous": r.choice([-45, 45, 60]), "complement": 180 + r.choice([-15, 0, 15]),
           "triad": r.choice([120, 240]), "split": r.choice([150, 210]), "mono": r.choice([-20, 20])}[harmony]
    g = {
        "seed": seed, "name": make_name(seed),
        # --- colour ---
        "hue": hue, "harmony": harmony, "accent_hue": (hue + off) % 360,
        "glow_hue": (hue + r.choice([off, off + 60, 180, 90, 270])) % 360,
        "sat": r.uniform(0.38, 0.72), "light": r.uniform(-0.04, 0.05),
        "horn_tone": r.choice(HORN_TONES),
        # --- body ---
        "torso": r.choice(TORSOS), "torso_h": r.uniform(0.9, 1.3), "torso_w": r.uniform(0.82, 1.18),
        "head": r.choice(HEADS), "head_s": r.uniform(0.8, 1.1), "head_ar": r.uniform(0.9, 1.25),
        "neck": r.choice([0.15, 0.25, 0.35]),
        # --- face ---
        "eye_n": r.choice(EYE_COUNTS), "eye_style": r.choice(EYE_STYLES), "eye_s": r.uniform(0.9, 1.15),
        "brow": r.choice([True, True, False]), "mouth": r.choice(MOUTHS), "nostrils": r.choice([True, False]),
        # --- extras ---
        "top": r.choice(TOPS), "top_s": r.uniform(0.8, 1.3), "side": r.choice(SIDES),
        "arms": r.choice(ARMS), "arm_s": r.uniform(0.85, 1.25), "arm_pose": r.uniform(0.2, 1.0),
        "legs": r.choice(LEGS), "leg_s": r.uniform(0.9, 1.35),
        "wings": r.choice(WINGS), "wing_s": r.uniform(0.8, 1.15), "wing_tilt": r.uniform(0.5, 1.1),
        "tail": r.choice(TAILS), "tail_side": r.choice([-1, 1]), "tail_s": r.uniform(0.8, 1.2),
        "armour": r.choice(ARMOURS), "marking": r.choice(MARKINGS),
        "fx": r.choice(FX),
        "egg_runes": [[(r.uniform(-1, 1), r.uniform(-1, 1)) for _ in range(r.choice([3, 4, 5]))]
                      for _ in range(r.choice([2, 3, 3, 4]))],
    }
    return g


# Discrete axes that change the SILHOUETTE or face (used for the variety check).
DISTINCT_AXES = ["torso", "head", "eye_n", "eye_style", "mouth", "top", "side", "arms", "legs", "wings", "tail",
                 "armour", "marking", "harmony", "horn_tone", "brow", "nostrils", "fx"]


def genome_distance(a, b):
    """How different two genomes are: number of discrete axes that differ + colour distance (0..1)."""
    d = sum(1 for k in DISTINCT_AXES if a[k] != b[k])
    dh = abs((a["hue"] - b["hue"] + 180) % 360 - 180) / 180
    return d + dh


def palette(g, dull=0.0, shine=0.0):
    """The monster's colours. Care pushes them: neglect (`dull` 0..1) = washed-out and dark, `shine` 0..1 = vivid and bright."""
    h, ah, gh = g["hue"], g["accent_hue"], g["glow_hue"]
    s = g["sat"] * (1 - 0.6 * dull) * (1 + 0.18 * shine)
    dl = g["light"] - 0.05 * dull + 0.04 * shine
    sa = (0.8 - 0.35 * dull)
    return {
        "OUT": hls_hex(h + 12, 0.07, 0.40),
        "B_D": hls_hex(h - 16, 0.24 + dl, s * 0.9),
        "B_M": hls_hex(h, 0.40 + dl, s),
        "B_L": hls_hex(h + 16, 0.62 + dl, s * 1.05),
        "ACC": hls_hex(ah, 0.74 + dl, sa),
        "ACC_D": hls_hex(ah, 0.42 + dl, sa * 0.8),
        "GLOW": hls_hex(gh, 0.58 + 0.04 * shine - 0.06 * dull, 1.0 - 0.3 * dull),
        "HI": hls_hex(gh, 0.93, 0.9),
    }
