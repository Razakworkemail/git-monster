"""Balance report: thousands of simulated battles.   python3 tests/battle_sim.py [N_PAIRS]

Reads the numbers in git_monster/battle_config.py, so tweak them and re-run to see what changes.
"""
import os
import random
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from git_monster import battle as BT, battle_config as B  # noqa: E402
from git_monster.genome import make_genome  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
rnd = random.Random(7)
SEEDS = ["user%05d" % i for i in range(400)]
GOOD = dict(hu=15, cl=90, ha=90, rh=85, rp=80)
AVG = dict(hu=40, cl=60, ha=55, rh=55, rp=50)
BAD = dict(hu=85, cl=15, ha=15, rh=20, rp=20)
_fcache = {}


def snap(seed, stage, care):
    return dict(v=1, u=seed, n="", s=stage, **care)


def fight(sa, sb, nonce):
    r = BT.battle(sa, sb, nonce)
    return r


def rate(pairs):
    """pairs: iterable of (snapA, snapB). Returns win rate of A, avg rounds, timeouts."""
    w = n = rounds = to = 0
    for i, (a, b) in enumerate(pairs):
        r = fight(a, b, i)
        w += r["winner"] == "a"
        n += 1
        rounds += r["rounds"]
        to += r["timeout"]
    return w / n, rounds / n, to / n


def two_seeds():
    a, b = rnd.sample(SEEDS, 2)
    return a, b


def line(label, res):
    print(f"  {label:<46} win {res[0]*100:5.1f}%   avg rounds {res[1]:4.1f}   timeouts {res[2]*100:.1f}%")


def main():
    print(f"Battle balance report ({N} pairs per scenario; every number comes from battle_config.py)\n")
    print("1) Same stage, same care (should be ~50%: nobody is broken)")
    for stage, nm in ((3, "adult"), (2, "teen"), (1, "baby")):
        line(f"{nm} vs {nm}, both average care", rate((snap(a, stage, AVG), snap(b, stage, AVG)) for a, b in (two_seeds() for _ in range(N))))

    print("\n2) Care matters (different monsters, same stage)")
    for stage, nm in ((3, "adult"), (2, "teen"), (1, "baby")):
        line(f"{nm}: well cared for vs neglected", rate((snap(a, stage, GOOD), snap(b, stage, BAD)) for a, b in (two_seeds() for _ in range(N))))
    line("adult: good care vs average care", rate((snap(a, 3, GOOD), snap(b, 3, AVG)) for a, b in (two_seeds() for _ in range(N))))
    line("adult: average care vs neglected", rate((snap(a, 3, AVG), snap(b, 3, BAD)) for a, b in (two_seeds() for _ in range(N))))
    line("SAME monster: good care vs neglect (mirror)", rate((snap("user00001", 3, GOOD), snap("user00001", 3, BAD)) for _ in range(N)))

    print("\n3) Stage matters")
    line("adult vs teen (average care)", rate((snap(a, 3, AVG), snap(b, 2, AVG)) for a, b in (two_seeds() for _ in range(N))))
    line("adult vs baby (average care)", rate((snap(a, 3, AVG), snap(b, 1, AVG)) for a, b in (two_seeds() for _ in range(N))))
    line("teen vs baby (average care)", rate((snap(a, 2, AVG), snap(b, 1, AVG)) for a, b in (two_seeds() for _ in range(N))))
    line("baby (perfect care) vs adult (neglected)", rate((snap(a, 1, GOOD), snap(b, 3, BAD)) for a, b in (two_seeds() for _ in range(N))))
    line("adult (neglected) vs baby (perfect care)", rate((snap(a, 3, BAD), snap(b, 1, GOOD)) for a, b in (two_seeds() for _ in range(N))))

    print("\n4) Types (adults, average care). 'advantage' = the attacker's element beats the other's")
    elem = {s: BT.element_of(make_genome(s)) for s in SEEDS}
    by = defaultdict(list)
    for s in SEEDS:
        by[elem[s]].append(s)
    print("   how many of 400 usernames get each element:", {k: len(v) for k, v in by.items()})
    for ea in B.ELEMENTS:
        for eb in B.ELEMENTS:
            if ea == eb:
                continue
            pairs = [(snap(rnd.choice(by[ea]), 3, AVG), snap(rnd.choice(by[eb]), 3, AVG)) for _ in range(N)]
            tag = "advantage" if B.BEATS[ea] == eb else "disadvantage"
            line(f"{ea} vs {eb}  ({tag})", rate(pairs))
    line("same element mirror", rate([(snap(a, 3, AVG), snap(b, 3, AVG)) for a, b in ((rnd.choice(by["Flame"]), rnd.choice(by["Flame"])) for _ in range(N))]))

    print("\n5) Is any single monster broken? (each of 400 adults vs 25 random peers, average care)")
    wr = {}
    for s in SEEDS:
        res = rate((snap(s, 3, AVG), snap(rnd.choice(SEEDS), 3, AVG)) for _ in range(80))
        wr[s] = res[0]
    vals = sorted(wr.values())
    print(f"  per-monster win rate: min {vals[0]*100:.0f}%  5th pct {vals[len(vals)//20]*100:.0f}%  median {vals[len(vals)//2]*100:.0f}%  95th pct {vals[-len(vals)//20]*100:.0f}%  max {vals[-1]*100:.0f}%")
    gcache = {s: make_genome(s) for s in SEEDS}
    stat_rows = {}
    for s in SEEDS:
        stat_rows[s] = BT.make_fighter(snap(s, 3, AVG))
    print("  strongest 3:", [(s, f"{wr[s]*100:.0f}%", stat_rows[s]["stats"]) for s in sorted(wr, key=wr.get)[-3:]])
    print("  weakest 3:  ", [(s, f"{wr[s]*100:.0f}%", stat_rows[s]["stats"]) for s in sorted(wr, key=wr.get)[:3]])
    print("  stat ranges (adult, avg care): " + ", ".join(f"{k} {min(f['stats'][k] for f in stat_rows.values())}-{max(f['stats'][k] for f in stat_rows.values())}" for k in BT.STATS))
    print("\n  win rate by trait value (adults vs random peers; each trait value should sit near 50%):")
    worst = []
    for axis in B.TRAIT_WEIGHTS:
        for v in B.TRAIT_WEIGHTS[axis]:
            ss = [s for s in SEEDS if gcache[s][axis] == v]
            if len(ss) >= 8:
                worst.append((sum(wr[s] for s in ss) / len(ss), axis, v, len(ss)))
    worst.sort()
    print("   lowest :", ", ".join(f"{a}={v} {p*100:.0f}%" for p, a, v, n in worst[:5]))
    print("   highest:", ", ".join(f"{a}={v} {p*100:.0f}%" for p, a, v, n in worst[-5:]))
    mv = defaultdict(list)
    for s in SEEDS:
        for m in stat_rows[s]["moves"]:
            mv[m["name"]].append(wr[s])
    print("   by move owned:", ", ".join(f"{k} {sum(v)/len(v)*100:.0f}%" for k, v in sorted(mv.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))))
    print("\nbattle lengths and shapes (adult vs adult average care):")
    lens, crits, supers, misses, acts = [], 0, 0, 0, 0
    for i in range(N):
        a, b = two_seeds()
        r = fight(snap(a, 3, AVG), snap(b, 3, AVG), i)
        lens.append(r["rounds"])
        for e in r["events"]:
            acts += 1
            crits += e["crit"]
            supers += e["eff"] == 1
            misses += not e["hit"]
    lens.sort()
    print(f"  rounds: median {lens[len(lens)//2]}, 10th pct {lens[len(lens)//10]}, 90th pct {lens[-len(lens)//10]}, max {lens[-1]}; per action: crit {crits/acts*100:.1f}%, super effective {supers/acts*100:.1f}%, miss {misses/acts*100:.1f}%")


if __name__ == "__main__":
    main()
