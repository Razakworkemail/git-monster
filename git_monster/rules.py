"""The game rules: decay, growth, feeding, cleaning and evolution.

Nothing in here touches git, files or the clock directly, so it is easy to test.
`now` is always passed in as a timezone-aware datetime.
"""
import hashlib
import math
import random
from datetime import datetime, timedelta, timezone

from . import config as C
from .forms import FORMS, children


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))


# ---- Seeded randomness ----------------------------------------------------
# Python's built-in hash() changes between runs, so we use sha256 instead.
# The same seed + stage always gives the same dice roll.
def seeded_rng(seed, label):
    digest = hashlib.sha256(f"{seed}:{label}".encode()).hexdigest()
    return random.Random(int(digest, 16))


SYLLABLES = ["mo", "zi", "bo", "ki", "ru", "pa", "lu", "ne", "to", "gru", "fi", "mu", "zor", "bli", "wo"]


def name_from_seed(seed):
    rng = seeded_rng(seed, "name")
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.choice((2, 3)))).capitalize()


# ---- Creating a monster -----------------------------------------------------
def new_state(seed, name, now):
    return {
        "version": 1,
        "seed": seed,
        "name": name or name_from_seed(seed),
        "born": iso(now),
        "last_tick": iso(now),
        "stats": dict(C.START_STATS),
        "growth": 0.0,
        "stage": 0,                       # index into config.STAGES
        "lineage": [],                    # chosen form ids, e.g. ["puff", "fuzzhorn"]
        "stage_stats": {"hours": 0.0, "hap_hours": 0.0, "xp_start": 0.0},
        "day": {"date": now.strftime("%Y-%m-%d"), "food": 0, "scrub": 0, "xp": 0.0},
        "totals": {"commits": 0, "feeds": 0, "cleans": 0},
        "evolutions": [],                 # permanent record of every evolution
        "log": [{"at": iso(now), "text": "An egg appeared!"}],
    }


def form_of(state):
    """The id of the current form, or None while it is still an egg."""
    return state["lineage"][-1] if state["lineage"] else None


def add_log(state, now, text):
    state["log"].append({"at": iso(now), "text": text})
    del state["log"][:-30]               # keep the last 30 entries


# ---- Time passing ----------------------------------------------------------
def _decay(state, hours):
    s = state["stats"]
    s["hunger"] = clamp(s["hunger"] + C.HUNGER_PER_HOUR * hours)
    s["cleanliness"] = clamp(s["cleanliness"] - C.DIRT_PER_HOUR * hours)
    # Happiness slowly relaxes toward "how well cared for it is right now".
    target = 0.5 * (100 - s["hunger"]) + 0.5 * s["cleanliness"]
    k = 1 - math.exp(-hours / C.HAPPY_TAU_HOURS)
    s["happiness"] = clamp(s["happiness"] + (target - s["happiness"]) * k)


def _grow(state, hours):
    s = state["stats"]
    rate = C.GROWTH_PER_HOUR
    if s["hunger"] > C.GROWTH_HUNGER_LIMIT or s["cleanliness"] < C.GROWTH_DIRT_LIMIT:
        rate *= C.GROWTH_NEGLECT_FACTOR     # starving or filthy -> barely grows
    rate *= 0.5 + s["happiness"] / 100      # happy monsters grow up to 3x faster than sad ones
    state["growth"] += rate * hours
    # Book-keeping used to pick the next form: time spent and happiness-hours in this stage.
    st = state["stage_stats"]
    st["hours"] += hours
    st["hap_hours"] += s["happiness"] * hours


def _is_scrub(subject):
    low = subject.lower()
    return any(w in low for w in C.SCRUB_WORDS)


def _apply_commit(state, subject):
    """One commit = food, a little joy, a little growth (and a scrub if it's a tidy commit)."""
    s, day = state["stats"], state["day"]
    state["totals"]["commits"] += 1
    food = min(C.COMMIT_FOOD, C.COMMIT_FOOD_DAILY_CAP - day["food"])
    if food > 0:
        s["hunger"] = clamp(s["hunger"] - food)
        s["happiness"] = clamp(s["happiness"] + C.COMMIT_JOY)
        day["food"] += food
    xp = min(C.COMMIT_XP, C.COMMIT_XP_DAILY_CAP - day["xp"])
    if xp > 0:
        state["growth"] += xp
        day["xp"] += xp
    if _is_scrub(subject):
        scrub = min(C.SCRUB_AMOUNT, C.SCRUB_DAILY_CAP - day["scrub"])
        if scrub > 0:
            s["cleanliness"] = clamp(s["cleanliness"] + scrub)
            day["scrub"] += scrub


def tick(state, commits, now):
    """Move the monster forward from state['last_tick'] to `now`.

    `commits` is a list of (datetime, subject) for commits made in that window.
    We replay time in 6-hour steps so that being away for a month plays out
    properly instead of being one big jump. Returns a list of event strings.
    """
    t = parse_iso(state["last_tick"])
    if now <= t:
        return []
    commits = sorted(commits, key=lambda c: c[0])
    events = []
    while t < now:
        t2 = min(now, t + timedelta(hours=C.STEP_HOURS))
        hours = (t2 - t).total_seconds() / 3600
        date = t2.strftime("%Y-%m-%d")
        if state["day"]["date"] != date:                 # new day -> reset the daily caps
            state["day"] = {"date": date, "food": 0, "scrub": 0, "xp": 0.0}
        _decay(state, hours)
        for ts, subject in commits:
            if t < ts <= t2:
                _apply_commit(state, subject)
        _grow(state, hours)
        events += maybe_evolve(state, t2)
        t = t2
    state["last_tick"] = iso(now)
    return events


# ---- Evolution --------------------------------------------------------------
def stage_report(state):
    """Average happiness (0..1) and growth pace (0..1) for the current stage."""
    st, s = state["stage_stats"], state["stats"]
    if st["hours"] > 0:
        happy = st["hap_hours"] / st["hours"] / 100
        pace = (state["growth"] - st["xp_start"]) / st["hours"] / C.PACE_REFERENCE
    else:
        happy, pace = s["happiness"] / 100, 0.5
    return clamp(happy, 0, 1), clamp(pace, 0, 1)


def choose_form(seed, stage_idx, parent_id, happy, pace):
    """Pick the next form: weighted by care, plus a seeded dice roll.

    weight = 1 + AFFINITY_STRENGTH * closeness^2   (see config.py)
    The "1 +" means every branch is always possible (so it is never fully
    predictable); the closeness term makes the form that matches your care
    much more likely. The dice roll is seeded, so it never changes on re-render.
    Returns (form_id, {form_id: weight}).
    """
    options = children(parent_id)
    weights = {}
    for fid in options:
        ah, ap = FORMS[fid]["aff"]
        distance = math.hypot(happy - ah, pace - ap)
        closeness = max(0.0, 1 - distance / C.AFFINITY_RADIUS)
        weights[fid] = 1 + C.AFFINITY_STRENGTH * closeness ** 2
    roll = seeded_rng(seed, f"stage{stage_idx}").random() * sum(weights.values())
    acc = 0.0
    for fid in options:
        acc += weights[fid]
        if roll <= acc:
            return fid, weights
    return options[-1], weights


def maybe_evolve(state, now):
    events = []
    while state["stage"] < len(C.STAGES) - 1 and state["growth"] >= C.GROWTH_AT[state["stage"] + 1]:
        happy, pace = stage_report(state)
        parent = form_of(state) or "egg"
        fid, weights = choose_form(state["seed"], state["stage"] + 1, parent, happy, pace)
        state["stage"] += 1
        state["lineage"].append(fid)
        state["stage_stats"] = {"hours": 0.0, "hap_hours": 0.0, "xp_start": state["growth"]}
        text = (f"Evolved into {FORMS[fid]['name']} ({C.STAGES[state['stage']]})! "
                f"happiness {happy:.0%}, pace {pace:.0%}")
        add_log(state, now, text)
        state["evolutions"].append({
            "at": iso(now), "stage": C.STAGES[state["stage"]], "form": fid,
            "happiness": round(happy, 3), "pace": round(pace, 3),
            "weights": {k: round(v, 2) for k, v in weights.items()}})
        events.append(text)
    return events


# ---- Player actions -----------------------------------------------------------
def feed(state, now):
    s = state["stats"]
    if s["hunger"] < C.FEED_MIN_HUNGER:
        return "Not hungry right now. (Feed me later!)"
    s["hunger"] = clamp(s["hunger"] - C.FEED_AMOUNT)
    s["cleanliness"] = clamp(s["cleanliness"] - C.FEED_MESS)
    s["happiness"] = clamp(s["happiness"] + C.FEED_JOY)
    state["totals"]["feeds"] += 1
    msg = "Nom nom nom! Fed."
    add_log(state, now, msg)
    return msg


def clean(state, now):
    s = state["stats"]
    if s["cleanliness"] >= C.CLEAN_MAX_DIRT:
        return "Already sparkling. No bath needed."
    s["cleanliness"] = clamp(s["cleanliness"] + C.CLEAN_AMOUNT)
    s["happiness"] = clamp(s["happiness"] + C.CLEAN_JOY)
    state["totals"]["cleans"] += 1
    msg = "Splish splash! Squeaky clean."
    add_log(state, now, msg)
    return msg


def mood(state):
    """Summarise the stats into flags the artwork uses."""
    s = state["stats"]
    return {
        "happy": s["happiness"] >= 70,
        "sad": s["happiness"] < 35,
        "hungry": s["hunger"] >= 70,
        "dirty": s["cleanliness"] <= 35,
    }
