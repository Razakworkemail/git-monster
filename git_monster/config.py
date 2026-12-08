"""All the numbers that control the game, in one place.

Want a hungrier monster? Faster evolutions? Change a number here and re-run.
Every stat is on a 0..100 scale.
"""

# ---- Time -------------------------------------------------------------
STEP_HOURS = 6            # the simulation moves in 6-hour steps when catching up

# ---- Passive decay (per hour, while you are away) -----------------------
HUNGER_PER_HOUR = 0.8     # hunger rises: ~19 per day.  0 = full, 100 = starving
DIRT_PER_HOUR = 0.5       # cleanliness falls: ~12 per day.  100 = sparkling
HAPPY_TAU_HOURS = 12      # happiness drifts toward "how well cared for" with this time constant

# ---- Git activity ("commits are food") -----------------------------------
COMMIT_FOOD = 8           # each commit lowers hunger by this much...
COMMIT_FOOD_DAILY_CAP = 40  # ...but at most this much per day (no spam-feeding)
COMMIT_JOY = 2            # each commit also cheers it up a little
COMMIT_XP = 1.0           # each commit adds growth...
COMMIT_XP_DAILY_CAP = 5   # ...up to this much per day
# Tidy commits scrub the monster. A commit whose message contains one of these
# words counts as "cleaning" (fix, refactor, tests, docs...).
SCRUB_WORDS = ("fix", "refactor", "clean", "tidy", "lint", "test", "docs", "chore", "format", "typo")
SCRUB_AMOUNT = 6
SCRUB_DAILY_CAP = 30
# Commits made by the bot itself should not feed the monster.
IGNORE_SUBJECTS = ("chore: tend the monster",)

# ---- Explicit actions ---------------------------------------------------
FEED_AMOUNT = 35          # `feed` lowers hunger by this much
FEED_MIN_HUNGER = 15      # ...but only if hunger is at least this (no overfeeding)
FEED_MESS = 5             # eating is messy: cleanliness drops a little
FEED_JOY = 4
CLEAN_AMOUNT = 45         # `clean` raises cleanliness by this much
CLEAN_MAX_DIRT = 85       # ...but only if cleanliness is below this
CLEAN_JOY = 3

# ---- Growth --------------------------------------------------------------
GROWTH_PER_HOUR = 0.10    # base growth per hour...
GROWTH_NEGLECT_FACTOR = 0.2   # ...but only 20% of it when starving or filthy
GROWTH_HUNGER_LIMIT = 60  # "starving" means hunger above this
GROWTH_DIRT_LIMIT = 30    # "filthy" means cleanliness below this
# Growth needed to reach each stage: egg, baby, teen, adult.
STAGES = ("egg", "baby", "teen", "adult")
GROWTH_AT = (0, 10, 45, 120)

# ---- Evolution -----------------------------------------------------------
# "Pace" compares your growth speed in a stage with this reference (growth/hour),
# roughly what you get from daily commits plus decent care.
PACE_REFERENCE = 0.3
# How strongly your care steers the choice. 0 = pure dice roll.
# Each form likes a (happiness, pace) point. distance = how far your care was from it.
#   closeness = max(0, 1 - distance / AFFINITY_RADIUS)     (1 = perfect match)
#   weight    = 1 + AFFINITY_STRENGTH * closeness**2
# A perfect match is ~9x as likely as a far-off one, but every branch stays possible.
AFFINITY_STRENGTH = 8.0
AFFINITY_RADIUS = 1.2

# ---- Starting stats ------------------------------------------------------
START_STATS = {"hunger": 30.0, "cleanliness": 80.0, "happiness": 70.0}

STATE_DIR = ".git-monster"
STATE_FILE = "state.json"
