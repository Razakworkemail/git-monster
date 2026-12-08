"""Parity test: the browser version (docs/js/) must make the SAME monsters as the Python version.

Python computes everything (genomes, names, titles, palettes, rendered pixel grids, a rules scenario)
and node recomputes it with the JavaScript port; any difference fails the test.

    python3 tests/parity.py            # needs node (v18+)
    python3 tests/parity.py --quick    # fewer cases
    python3 tests/parity.py --seeds=400   # many more random usernames
"""
import json
import os
import random
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from hashlib import sha256

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import export_data  # noqa: E402
from git_monster import art, battle as BT, config as C, genome as G, rules  # noqa: E402

QUICK = "--quick" in sys.argv
SEEDS = ["razakworkemail", "torvalds", "octocat", "gaearon", "Ünïcode-ñame", "a", "x" * 40, "12345", "UPPER", "with space", "日本語", "emoji🙂"]
rnd = random.Random(2026)
N_EXTRA = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--seeds=")), 8 if QUICK else 52)
SEEDS += ["user%04d" % rnd.randrange(10000) for _ in range(N_EXTRA)]
STAT_SETS = {
    "normal": {"hunger": 30.0, "cleanliness": 80.0, "happiness": 70.0},
    "happy": {"hunger": 20.0, "cleanliness": 90.0, "happiness": 92.5},
    "sad": {"hunger": 55.0, "cleanliness": 50.0, "happiness": 20.0},
    "hungry": {"hunger": 88.0, "cleanliness": 60.0, "happiness": 50.0},
    "dirty": {"hunger": 40.0, "cleanliness": 12.0, "happiness": 45.0},
}


def pixels(canvas):
    return sorted((x, y, c) for (x, y), c in canvas.items() if 0 <= x < 64 and 0 <= y < 64)


def digest(px):
    return sha256(";".join(f"{x},{y},{c}" for x, y, c in px).encode()).hexdigest()


def genome_cases():
    out = []
    for seed in SEEDS:
        g = G.make_genome(seed)
        out.append({"seed": seed, "genome": g, "name": G.make_name(seed),
                    "titles": [[s, h, G.title_for(seed, s, h)] for s in (0, 1, 2, 3) for h in (0.2, 0.5, 0.9)],
                    "palettes": [[d, s, G.palette(g, d, s)] for d, s in ((0, 0), (0.7, 0), (0, 0.8), (0.3, 0.3))]})
    return out


def render_cases():
    out = []
    for seed in SEEDS:
        for si, (name, stats) in enumerate(STAT_SETS.items()):
            if QUICK and si > 1:
                continue
            for stage, growth in ((0, 1.0), (0, 6.5), (1, 12.0), (2, 50.0), (3, 130.0)):
                r = random.Random(f"{seed}/{name}/{stage}")
                evo = [{"happiness": round(r.random(), 3), "pace": round(r.random(), 3)} for _ in range(stage)]
                state = {"seed": seed, "stage": stage, "growth": growth, "stats": dict(stats), "evolutions": evo}
                for frame in ((0, 1, 2, 3) if si == 0 else (1,)):
                    art._cache.clear()
                    px = pixels(art.compose(state, frame)[0])
                    out.append({"id": f"{seed}|{name}|{stage}|{growth}|f{frame}", "state": state, "frame": frame,
                                "sha": digest(px), "n": len(px), "_px": px})
    return out


def ms(dt):
    return int(dt.timestamp() * 1000)


def scenario_cases():
    out = []
    for seed in SEEDS[:12 if QUICK else 24]:
        r = random.Random(f"scn/{seed}")
        start = datetime(2026, 11, 20, r.randrange(24), r.randrange(60), r.randrange(60), tzinfo=timezone.utc)
        state = rules.new_state(seed, None, start)
        sc = {"id": seed, "seed": seed, "start": ms(start), "initial": json.loads(json.dumps(state)), "steps": []}
        now = start
        for _ in range(60):
            kind = r.choice(["tick", "tick", "tick", "feed", "clean"])
            now += timedelta(milliseconds=r.choice([60000, 3600000, 5 * 3600000, 9 * 3600000 + 1234, 26 * 3600000 + 777, 3 * 86400000]))
            if kind == "tick":
                commits = []
                if r.random() < 0.6:
                    back = ms(now) - ms(datetime.strptime(state["last_tick"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc))
                    for _ in range(r.randrange(1, 9)):
                        t = ms(now) - r.randrange(max(back, 1))
                        commits.append([t, r.choice(["add feature", "fix: bug", "Refactor parser", "update docs", "wip", "TIDY up", "typo"])])
                py_commits = [(datetime.fromtimestamp(t / 1000, timezone.utc), s) for t, s in commits]
                msg = rules.tick(state, py_commits, now)
                op = ["tick", ms(now), commits]
            elif kind == "feed":
                msg = rules.feed(state, now)
                op = ["feed", ms(now), None]
            else:
                msg = rules.clean(state, now)
                op = ["clean", ms(now), None]
            sc["steps"].append({"op": op, "state": json.loads(json.dumps(state)), "msg": msg})
        out.append(sc)
    return out


def battle_cases():
    """Fighters, codes, whole fights and rewards. Python computes them; node must reproduce every number."""
    care_sets = [(30, 80, 70, 60, 60), (10, 95, 95, 90, 90), (90, 5, 5, 10, 10), (50, 50, 50, 50, 50), (0, 100, 100, 100, 100), (100, 0, 0, 0, 0)]
    out = {"fighters": [], "fights": [], "codes": [], "bad": [], "rewards": []}
    r = random.Random("battle-parity")
    seeds = SEEDS[:30] if QUICK else SEEDS
    for seed in seeds:
        for stage in (1, 2, 3):
            hu, cl, ha, rh, rp = r.choice(care_sets)
            snap = {"v": 1, "u": seed.strip().lstrip("@").lower()[:39] or "x", "n": G.make_name(seed) if r.random() < .8 else "Rex 🙂 \"q\" \\", "s": stage,
                    "hu": hu, "cl": cl, "ha": ha, "rh": rh, "rp": rp}
            f = BT.make_fighter(snap)
            out["fighters"].append({"snap": snap, "fighter": f, "code": BT.encode(snap)})
    for i in range(len(out["fighters"])):
        a = out["fighters"][i]["snap"]
        b = out["fighters"][(i * 7 + 3) % len(out["fighters"])]["snap"]
        nonce = r.randrange(5)
        res = BT.battle(a, b, nonce)
        out["fights"].append({"a": a, "b": b, "nonce": nonce, "winner": res["winner"], "rounds": res["rounds"], "timeout": res["timeout"],
                              "events": res["events"], "fa": res["a"], "fb": res["b"], "code_a": res["code_a"], "code_b": res["code_b"]})
    for i in range(0, len(out["fighters"]), 5):
        w = BT.wild_snapshot(["@RazakWorkEmail", " torvalds ", "Ünïcode", "x" * 45][i % 4], 1 + i % 3)
        res = BT.battle(out["fighters"][i]["snap"], w, i)
        out["fights"].append({"a": out["fighters"][i]["snap"], "b": w, "nonce": i, "winner": res["winner"], "rounds": res["rounds"],
                              "timeout": res["timeout"], "events": res["events"], "fa": res["a"], "fb": res["b"],
                              "code_a": res["code_a"], "code_b": res["code_b"]})
    good = out["fighters"][0]["code"]
    for text in (good, f"Fight me! https://razakworkemail.github.io/git-monster/?b={good}&x=1", f"  {good}\n"):
        out["codes"].append({"text": text, "snap": BT.decode(text)})
    bads = ["", "hello", "GM1-", "GM1-abc-deadbeef", good[:-1] + ("0" if good[-1] != "0" else "1"), good[:20] + good[21:],
            BT.encode({**out["fighters"][0]["snap"], "ha": 200}), "GM1-" + "e30" + "-" + BT._checksum("{}")]
    for text in bads:
        try:
            BT.decode(text)
            out["bad"].append({"text": text, "error": None})
        except ValueError as e:
            out["bad"].append({"text": text, "error": str(e)})
    for k in range(12):
        state = {"stats": {"hunger": 30.0, "cleanliness": 80.0, "happiness": r.choice([10.0, 70.0, 97.0, 100.0])}, "growth": r.choice([0.0, 8.5]),
                 "day": {"date": "2026-12-08", "food": 0, "scrub": 0, "xp": 0.0, **({"battle_wins": r.randrange(5)} if k % 2 else {})}}
        init = json.loads(json.dumps(state))
        steps = []
        for _ in range(6):
            won = r.random() < .6
            res = BT.apply_result(state, won)
            steps.append({"won": won, "res": res, "state": json.loads(json.dumps(state))})
        out["rewards"].append({"initial": init, "steps": steps})
    return out


def main():
    if not export_data.os.path.exists(export_data.OUT) or open(export_data.OUT).read() != export_data.dump(export_data.build()):
        print("FAIL: docs/data.json is out of date. Run: python3 tools/export_data.py")
        return 1
    cases = {"genomes": genome_cases(), "renders": render_cases(), "scenarios": scenario_cases(), "battle": battle_cases()}
    px_by_id = {c["id"]: c.pop("_px") for c in cases["renders"]}
    with tempfile.TemporaryDirectory() as tmp:
        cf, mf = os.path.join(tmp, "cases.json"), os.path.join(tmp, "mismatch.json")
        with open(cf, "w", encoding="utf-8") as f:
            json.dump(cases, f)
        p = subprocess.run(["node", os.path.join(ROOT, "tests", "parity.mjs"), cf, mf], capture_output=True, text=True)
        print(p.stdout.strip()[-3000:] or p.stderr.strip()[-3000:])
        if p.returncode:
            if os.path.exists(mf):
                for cid, jspx in list(json.load(open(mf, encoding="utf-8")).items())[:3]:
                    a, b = {(x, y): c for x, y, c in px_by_id[cid]}, {(x, y): c for x, y, c in jspx}
                    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
                    print(f"  {cid}: {len(diff)} differing pixels, e.g. " + ", ".join(f"{k} py={a.get(k)} js={b.get(k)}" for k in diff[:5]))
            print("PARITY: FAIL")
            return 1
    n = len(cases["renders"])
    bc = cases["battle"]
    nev = sum(len(f["events"]) for f in bc["fights"])
    print(f"PARITY: battles OK ({len(bc['fighters'])} fighters, {len(bc['fights'])} fights, {nev} fight events, {len(bc['codes'])} codes and {len(bc['bad'])} damaged codes, {len(bc['rewards'])} reward runs)")
    print(f"PARITY: OK ({len(SEEDS)} seeds, {n} rendered frames, {len(cases['scenarios'])} rule scenarios: identical pixels, genomes and names; game numbers within 1e-9)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
