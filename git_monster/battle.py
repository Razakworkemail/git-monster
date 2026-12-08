"""Battles: two monsters fight a deterministic, seeded duel. Pure logic, no files, no clock.

    genome (seed)  ->  element, body-plan stat weights, moves        (what it IS)
    stage + care   ->  how strong it is right now                    (how well it was raised)
    snapshot       ->  a small dict you can share as a "battle code" (for friends to fight you)

Everything is derived from numbers in battle_config.py. The web version (docs/js/battle.js) is a
line-by-line port: tests/parity.py checks that both give the same fights.
"""
import base64
import hashlib
import json
import math

from . import battle_config as B, config as C
from .genome import make_genome, make_name, title_for
from .rules import clamp, seeded_rng

STATS = ("hp", "atk", "def", "spd")
CODE_PREFIX = "GM1"


# ---- what a monster is -------------------------------------------------------------------------------
def element_of(g):
    """Flame / Bloom / Tide from the palette's main hue (equal thirds of the colour wheel)."""
    h = g["hue"] % 360
    for name, (lo, hi) in B.HUE_RANGES.items():
        if (lo <= h < hi) if lo < hi else (h >= lo or h < hi):
            return name
    return B.ELEMENTS[0]


def weights(g):
    """Stat weights from the body plan. They always multiply to 1.0, so every monster has the same total power."""
    w = {k: 1.0 for k in STATS}
    for axis in sorted(B.TRAIT_WEIGHTS):                 # (sorted: the JSON file the browser reads is sorted too, and float sums depend on order)
        for stat, d in B.TRAIT_WEIGHTS[axis][g[axis]].items():
            w[stat] += d
    for key, stat, factor, centre in B.PROPORTION_WEIGHTS:
        val = 1.0
        for part in key.split("*"):
            val *= g[part]
        w[stat] += factor * (val - centre)
    w = {k: 1.0 + (v - 1.0) * B.WEIGHT_SCALE for k, v in w.items()}
    w = {k: max(B.WEIGHT_MIN, min(B.WEIGHT_MAX, v)) for k, v in w.items()}
    geo = math.sqrt(math.sqrt(w["hp"] * w["atk"] * w["def"] * w["spd"]))      # 4th root (two square roots give the same bits everywhere)
    return {k: v / geo for k, v in w.items()}


def has_glow(g):
    return ((g["horn_tone"] == "glow" and g["top"] != "none") or g["top"] in ("halo", "antennae")
            or g["tail"] == "flame" or g["eye_style"] == "visor" or g["eye_n"] == 4)


def move_candidates(g):
    out = []
    for key, values, move in B.MOVE_RULES:
        ok = has_glow(g) if key == "glow" else g[key] in values
        if ok and move not in out:
            out.append(move)
    return out


def moves_for(g, element):
    """2-3 moves picked from the monster's own parts (horns -> Gore, wings -> Dive, tentacles -> Bind, a glow -> Beam...)."""
    names = move_candidates(g)
    rng = seeded_rng(g["seed"], "moves")
    for i in range(len(names) - 1, 0, -1):               # shuffle (Fisher-Yates) so the parts take turns
        j = rng.randrange(i + 1)
        names[i], names[j] = names[j], names[i]
    names = names[:B.MAX_MOVES]
    for extra in B.FALLBACK_MOVES:
        if len(names) >= B.MIN_MOVES:
            break
        if extra not in names:
            names.append(extra)
    out = []
    for n in names:
        m = dict(B.MOVES[n])
        out.append({"name": n, "power": m["power"], "acc": m["acc"], "pierce": m.get("pierce", 0), "drain": m.get("drain", 0),
                    "slow": m.get("slow", 0), "element": m.get("element", element)})
    return out


def care_score(hunger, cleanliness, happiness, rec_happiness, pace):
    """0..1. All inputs are 0..100."""
    W = B.CARE_WEIGHTS
    return (W["happiness"] * happiness / 100 + W["cleanliness"] * cleanliness / 100 + W["fullness"] * (100 - hunger) / 100
            + W["recorded_happiness"] * rec_happiness / 100 + W["pace"] * pace / 100)


def make_fighter(snap):
    """A snapshot (see snapshot_of_state) -> everything the fight needs."""
    g = make_genome(snap["u"])
    element = element_of(g)
    care = care_score(snap["hu"], snap["cl"], snap["ha"], snap["rh"], snap["rp"])
    cm = B.CARE_MULT_MIN + (B.CARE_MULT_MAX - B.CARE_MULT_MIN) * care
    cm_spd = 1 + (cm - 1) * B.CARE_SPD_SHARE
    w = weights(g)
    stats = {}
    for k in STATS:
        mult = cm_spd if k == "spd" else cm
        stats[k] = max(1, round(B.BASE[k] * w[k] * B.STAGE_MULT[snap["s"]] * mult))
    return {"seed": snap["u"], "name": snap["n"] or make_name(snap["u"]), "stage": snap["s"], "element": element,
            "stats": stats, "moves": moves_for(g, element), "care": care,
            "title": title_for(snap["u"], snap["s"], snap["rh"] / 100)}


# ---- snapshots and battle codes --------------------------------------------------------------------
def snapshot_of_state(state):
    """The compact picture of a (CLI) monster that goes into a battle code."""
    stage = state["stage"]
    ev = state["evolutions"][stage - 1] if 0 < stage <= len(state["evolutions"]) else {"happiness": 0.6, "pace": 0.6}
    s = state["stats"]
    name = "".join(ch for ch in str(state["name"]) if ch >= " " and ch != "\x7f")[:20]
    return {"v": 1, "u": state["seed"], "n": name, "s": stage, "hu": int(round(s["hunger"])),
            "cl": int(round(s["cleanliness"])), "ha": int(round(s["happiness"])),
            "rh": int(round(ev["happiness"] * 100)), "rp": int(round(ev["pace"] * 100))}


def wild_snapshot(username, stage):
    """'A wild version of this username's monster': same genome, average care, the given stage."""
    seed = username.strip().lstrip("@").lower()[:39]
    W, R = B.WILD_STATS, B.WILD_RECORDED
    return {"v": 1, "u": seed, "n": make_name(seed), "s": stage, "hu": W["hunger"], "cl": W["cleanliness"], "ha": W["happiness"],
            "rh": R["happiness"], "rp": R["pace"]}


def _json(snap):
    keys = ["cl", "ha", "hu", "n", "rh", "rp", "s", "u", "v"]             # sorted: same text in Python and JavaScript
    return json.dumps({k: snap[k] for k in keys}, separators=(",", ":"), ensure_ascii=False)


def _checksum(text):
    return hashlib.sha256(("gm1|" + text).encode("utf-8")).hexdigest()[:8]


def encode(snap):
    """GM1-<base64url of compact JSON>-<8 hex checksum>. The checksum only catches typos and copy/paste damage.
    It is NOT anti-cheat: anyone can make a code with any numbers. Battles are for fun."""
    text = _json(snap)
    b64 = base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")
    return f"{CODE_PREFIX}-{b64}-{_checksum(text)}"


def find_code(text):
    """Pull a battle code out of whatever was pasted (a bare code, or a whole link)."""
    import re
    m = re.search(r"GM1-[A-Za-z0-9_-]+-[0-9a-f]{8}", text or "")
    return m.group(0) if m else None


def decode(code):
    """code -> snapshot. Raises ValueError with a friendly message if it is damaged or invalid."""
    code = find_code(code)
    if not code:
        raise ValueError("That does not look like a battle code (it starts with GM1-).")
    b64, chk = code[len(CODE_PREFIX) + 1:].rsplit("-", 1)          # (base64url can contain "-" itself, so split from the right)
    try:
        text = base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)).decode("utf-8")
        snap = json.loads(text)
    except Exception:
        raise ValueError("This battle code is damaged. Ask for it again.")
    if _checksum(text) != chk:
        raise ValueError("The checksum does not match: the code was changed or cut short.")
    ok = (isinstance(snap, dict) and snap.get("v") == 1 and isinstance(snap.get("u"), str) and 1 <= len(snap["u"]) <= 39
          and isinstance(snap.get("n"), str) and len(snap["n"]) <= 20 and snap.get("s") in (1, 2, 3)
          and all(isinstance(snap.get(k), int) and not isinstance(snap.get(k), bool) and 0 <= snap[k] <= 100 for k in ("hu", "cl", "ha", "rh", "rp")))
    if not ok:
        raise ValueError("This battle code has values the game does not understand.")
    return snap


# ---- the fight ------------------------------------------------------------------------------------------
def type_mult(attack_element, defender_element):
    if B.BEATS.get(attack_element) == defender_element:
        return B.SUPER_MULT
    if B.BEATS.get(defender_element) == attack_element:
        return B.RESIST_MULT
    return 1.0


def _eff(mult):
    return 1 if mult > 1 else (-1 if mult < 1 else 0)


def _expected(mv, f, t):
    return mv["power"] * mv["acc"] / 100 * type_mult(mv["element"], t["element"]) / (1 - mv["pierce"])


def fight(fa, fb, rng):
    """Run a whole battle between fighters a and b. Returns {winner, rounds, timeout, events}."""
    F = {"a": fa, "b": fb}
    hp = {"a": fa["stats"]["hp"], "b": fb["stats"]["hp"]}
    slow = {"a": 1.0, "b": 1.0}
    slowed = {"a": False, "b": False}
    events = []
    rounds = 0
    for rnd in range(1, B.MAX_ROUNDS + 1):
        rounds = rnd
        sa, sb = fa["stats"]["spd"] * slow["a"], fb["stats"]["spd"] * slow["b"]
        if sa > sb:
            order = ["a", "b"]
        elif sb > sa:
            order = ["b", "a"]
        else:
            order = ["a", "b"] if rng.random() < 0.5 else ["b", "a"]
        for who in order:
            if hp["a"] <= 0 or hp["b"] <= 0:
                break
            tgt = "b" if who == "a" else "a"
            f, t = F[who], F[tgt]
            moves = f["moves"]
            if rng.random() < B.EXPLORE:
                mv = moves[rng.randrange(len(moves))]
            else:
                mv = max(moves, key=lambda m: _expected(m, f, t))        # first best wins ties
            hit = rng.random() * 100 < mv["acc"]
            dmg, crit, eff, heal, slowed_now = 0, False, 0, 0, False
            if hit:
                crit = rng.random() < B.CRIT_CHANCE
                var = rng.uniform(B.VARIANCE[0], B.VARIANCE[1])
                mult = type_mult(mv["element"], t["element"])
                eff = _eff(mult)
                dmg = int(mv["power"] * (f["stats"]["atk"] / (t["stats"]["def"] * (1 - mv["pierce"]))) * B.DAMAGE_K * mult
                          * (B.CRIT_MULT if crit else 1) * var)
                dmg = max(1, dmg)
                dmg = min(dmg, hp[tgt])
                hp[tgt] -= dmg
                if mv["drain"]:
                    heal = min(int(dmg * mv["drain"]), F[who]["stats"]["hp"] - hp[who])
                    hp[who] += heal
                if mv["slow"] and not slowed[tgt]:
                    slowed[tgt] = True
                    slow[tgt] = 1 - mv["slow"]
                    slowed_now = True
            events.append({"round": rnd, "by": who, "to": tgt, "move": mv["name"], "hit": hit, "dmg": dmg, "crit": crit,
                           "eff": eff, "heal": heal, "slow": slowed_now, "hp_a": hp["a"], "hp_b": hp["b"]})
        if hp["a"] <= 0 or hp["b"] <= 0:
            break
    timeout = hp["a"] > 0 and hp["b"] > 0
    if hp["a"] <= 0:
        winner = "b"
    elif hp["b"] <= 0:
        winner = "a"
    else:
        winner = "a" if hp["a"] / fa["stats"]["hp"] >= hp["b"] / fb["stats"]["hp"] else "b"
    return {"winner": winner, "rounds": rounds, "timeout": timeout, "events": events}


def battle_seed(code_a, code_b, nonce):
    return f"{code_a}~{code_b}~{nonce}"


def battle(snap_a, snap_b, nonce=0):
    """Full pipeline: two snapshots (+ a rematch number) -> fighters and the fight. Same input, same fight, always."""
    ca, cb = encode(snap_a), encode(snap_b)
    fa, fb = make_fighter(snap_a), make_fighter(snap_b)
    res = fight(fa, fb, seeded_rng(battle_seed(ca, cb, nonce), "battle"))
    res.update({"a": fa, "b": fb, "code_a": ca, "code_b": cb, "nonce": nonce})
    return res


# ---- what a result does to the pet --------------------------------------------------------------------------
def apply_result(state, won):
    """Record the result and give the (small, capped) reward or penalty. Returns what happened.
    The caller should run rules.maybe_evolve afterwards (growth may have crossed a threshold)."""
    rec = state.setdefault("battles", {"wins": 0, "losses": 0})
    s = state["stats"]
    out = {"won": won, "rewarded": False, "joy": 0, "xp": 0.0, "wins_today": state["day"].get("battle_wins", 0)}
    if won:
        rec["wins"] += 1
        if out["wins_today"] < B.REWARDED_WINS_PER_DAY:
            state["day"]["battle_wins"] = out["wins_today"] + 1
            s["happiness"] = clamp(s["happiness"] + B.WIN_JOY)
            state["growth"] += B.WIN_XP
            out.update(rewarded=True, joy=B.WIN_JOY, xp=B.WIN_XP, wins_today=out["wins_today"] + 1)
    else:
        rec["losses"] += 1
        s["happiness"] = clamp(s["happiness"] - B.LOSS_SADNESS)
        out["joy"] = -B.LOSS_SADNESS
    return out
