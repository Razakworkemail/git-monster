"""Every number that controls battles, in one place (like config.py is for the pet game).

Want tougher babies, stronger type advantages or bigger crits? Change a number here, then run
    python3 tools/export_data.py     (the web version reads the same numbers from docs/data.json)
    python3 tests/battle_sim.py      (1000s of simulated battles: win rates, balance report)
"""

# ---- Stats -----------------------------------------------------------------------------------
# stat = BASE * (body-plan weight) * (stage multiplier) * (care multiplier)
BASE = {"hp": 130, "atk": 50, "def": 50, "spd": 50}
STAGE_MULT = {1: 0.55, 2: 0.78, 3: 1.0}          # baby, teen, adult. (An egg cannot fight.)
# Care score 0..1 = how well it is looked after. It scales HP / ATK / DEF (full range) and SPD (half the range).
CARE_MULT_MIN, CARE_MULT_MAX = 0.92, 1.08          # neglected .. perfectly cared for
CARE_SPD_SHARE = 0.5
CARE_WEIGHTS = {                                    # must add up to 1
    "happiness": 0.30,                              # happiness right now
    "cleanliness": 0.15,
    "fullness": 0.15,                               # = 100 - hunger
    "recorded_happiness": 0.20,                     # average happiness while it grew into this stage
    "pace": 0.20,                                   # growth pace while it grew into this stage
}
# What a "wild" copy of someone's monster looks like (average care):
WILD_STATS = {"hunger": 40, "cleanliness": 60, "happiness": 55}
WILD_RECORDED = {"happiness": 55, "pace": 50}       # percent

# ---- Body plan -> stat weights ------------------------------------------------------------------
# Each trait nudges the four stats. Weights start at 1.0, get these nudges (times WEIGHT_SCALE), are clamped to
# [WEIGHT_MIN, WEIGHT_MAX], then rescaled so the four weights multiply to exactly 1.0: every monster has the
# same total power, only the SHAPE of it (bruiser, glass cannon, speedster, tank...) differs.
WEIGHT_SCALE = 0.5
WEIGHT_MIN, WEIGHT_MAX = 0.62, 1.5
TRAIT_WEIGHTS = {
    "torso": {
        "egg": {"hp": .10, "spd": -.05}, "barrel": {"hp": .12, "def": .08, "spd": -.10},
        "vtaper": {"atk": .12, "hp": -.05, "spd": .02}, "pear": {"hp": .15, "atk": -.05, "spd": -.08},
        "slim": {"spd": .15, "def": -.10}, "diamond": {"atk": .08, "spd": .08, "hp": -.10},
        "blob": {"hp": .20, "spd": -.12}, "bell": {"def": .12, "spd": -.06},
    },
    "head": {
        "round": {}, "square": {"def": .08, "atk": .02}, "wedge": {"atk": .10, "def": -.04}, "oval": {"spd": .04},
        "skull": {"atk": .06, "hp": -.04}, "bucket": {"def": .10, "spd": -.05}, "pointy": {"atk": .06, "spd": .06, "hp": -.06},
        "toad": {"hp": .08, "spd": -.04},
    },
    "arms": {
        "none": {"spd": .04, "atk": -.06}, "stub": {}, "claw": {"atk": .08}, "blade": {"atk": .12, "def": -.04},
        "fist": {"atk": .08, "def": .05, "spd": -.06}, "tentacle": {"atk": .04, "spd": .04}, "four": {"atk": .10, "spd": .02},
        "raised": {"atk": .06, "def": -.06, "spd": .04},
    },
    "legs": {
        "stub2": {"def": .04, "spd": -.04}, "long2": {"spd": .12}, "spider4": {"spd": .10, "def": -.04},
        "tentacles": {"hp": .05, "spd": .02}, "coil": {"hp": .06, "def": .04, "spd": -.04}, "float": {"spd": .08, "def": -.06},
        "golem": {"def": .12, "hp": .06, "spd": -.14}, "digit2": {"spd": .06},
    },
    "wings": {
        "none": {}, "bat": {"spd": .08}, "blade": {"atk": .06, "spd": .04}, "butterfly": {"spd": .06, "def": -.04},
        "ghost": {"def": .04, "spd": .04}, "fins": {"spd": .03, "hp": .03},
    },
    "tail": {
        "none": {}, "whip": {"spd": .04}, "spade": {"atk": .04}, "flame": {"atk": .05}, "club": {"atk": .06, "spd": -.04},
        "fan": {"def": .04}, "scorpion": {"atk": .07, "spd": -.02},
    },
    "armour": {"none": {}, "pauldrons": {"def": .10}, "chest_gem": {"def": .06, "hp": .04}, "ribs": {"def": .08, "spd": -.02}, "belly": {"hp": .08}},
    "top": {
        "none": {}, "horns": {"atk": .06}, "ram": {"atk": .08, "def": .02}, "antlers": {"atk": .05, "spd": .02}, "unicorn": {"atk": .07},
        "cat_ears": {"spd": .05}, "long_ears": {"spd": .06, "def": -.03}, "frill": {"def": .04}, "mohawk": {"atk": .04},
        "antennae": {"spd": .04}, "crown": {"hp": .04, "def": .03}, "halo": {"hp": .06},
    },
    "mouth": {
        "none": {"hp": .03}, "fangs": {"atk": .06}, "grin": {"spd": .03}, "maw": {"atk": .08, "def": -.02}, "beak": {"atk": .05, "spd": .02},
        "tusks": {"atk": .06, "def": .02}, "mandibles": {"atk": .06}, "smirk": {"spd": .03},
    },
    "eye_style": {"angry": {"atk": .04}, "slit": {"spd": .03}, "orb": {}, "hollow": {"def": .03}, "visor": {"def": .04, "spd": -.02}, "round": {"hp": .03}},
}
# Continuous body proportions add a little too: stat += FACTOR * (value - CENTRE)
PROPORTION_WEIGHTS = [
    # (genome key or "torso_h*torso_w", stat, factor, centre)
    ("torso_h*torso_w", "hp", 0.45, 1.1),
    ("arm_s", "atk", 0.30, 1.05),
    ("leg_s", "spd", 0.30, 1.12),
    ("torso_w", "def", 0.30, 1.0),
]

# ---- Elements: a rock-paper-scissors triangle ---------------------------------------------------------
# The element comes from the palette (the monster's main hue, 0-360).
ELEMENTS = ["Flame", "Bloom", "Tide"]
HUE_RANGES = {"Flame": [330, 90], "Bloom": [90, 210], "Tide": [210, 330]}   # [from, to) going round the colour wheel
BEATS = {"Flame": "Bloom", "Bloom": "Tide", "Tide": "Flame"}            # Flame burns Bloom, Bloom soaks up Tide, Tide douses Flame
SUPER_MULT, RESIST_MULT = 1.15, 0.90

# ---- Moves -------------------------------------------------------------------------------------------
# name: power, accuracy %, extras. pierce = share of the target's DEF ignored; drain = share of damage healed;
# slow = the target's SPD drops by this share (once per battle).
MOVES = {
    "Gore":    {"power": 60, "acc": 90},
    "Dive":    {"power": 62, "acc": 88},
    "Bind":    {"power": 46, "acc": 95, "slow": 0.25},
    "Beam":    {"power": 54, "acc": 90, "pierce": 0.15},
    "Slash":   {"power": 55, "acc": 94},
    "Cleave":  {"power": 68, "acc": 82},
    "Pummel":  {"power": 58, "acc": 92},
    "Stomp":   {"power": 62, "acc": 86},
    "Bite":    {"power": 50, "acc": 100, "drain": 0.25},
    "Sting":   {"power": 54, "acc": 96},
    "Bonk":    {"power": 60, "acc": 88},
    "Lash":    {"power": 50, "acc": 100},
    "Tackle":  {"power": 55, "acc": 100, "element": "Normal"},
    "Headbutt": {"power": 62, "acc": 94, "element": "Normal"},
}
# Which traits give which move: (genome key, [values], move). "glow" is special: see battle.move_candidates().
MOVE_RULES = [
    ("top", ["horns", "ram", "antlers", "unicorn"], "Gore"),
    ("side", ["side_horns"], "Gore"),
    ("mouth", ["tusks"], "Gore"),
    ("wings", ["bat", "blade", "butterfly", "ghost", "fins"], "Dive"),
    ("arms", ["tentacle"], "Bind"),
    ("legs", ["tentacles", "coil"], "Bind"),
    ("glow", [], "Beam"),
    ("arms", ["claw", "four", "raised"], "Slash"),
    ("arms", ["blade"], "Cleave"),
    ("arms", ["fist"], "Pummel"),
    ("legs", ["golem"], "Stomp"),
    ("mouth", ["fangs", "maw", "mandibles", "beak"], "Bite"),
    ("tail", ["scorpion"], "Sting"),
    ("tail", ["club"], "Bonk"),
    ("tail", ["whip", "spade", "fan"], "Lash"),
]
FALLBACK_MOVES = ["Tackle", "Headbutt"]        # used to fill up to MIN_MOVES
MIN_MOVES, MAX_MOVES = 2, 3

# ---- The fight --------------------------------------------------------------------------------------
DAMAGE_K = 0.30                    # damage = power * (ATK / DEF) * DAMAGE_K * modifiers
VARIANCE = (0.75, 1.10)            # damage roll
CRIT_CHANCE, CRIT_MULT = 0.12, 1.6
EXPLORE = 0.20                     # how often a monster picks a random move instead of the best one
MAX_ROUNDS = 25                    # then the one with more HP left wins

# ---- Rewards (for the pet) ----------------------------------------------------------------------------
WIN_JOY = 5                        # happiness for a win...
WIN_XP = 0.5                       # ...and growth
LOSS_SADNESS = 3                   # happiness lost on a loss
REWARDED_WINS_PER_DAY = 3          # wins beyond this still count in the record but give no bonus (no farming)
