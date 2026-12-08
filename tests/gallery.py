"""Sprite sheets (made with Pillow): every archetype, the uniqueness grid, moods, one full life line.

    python3 tests/gallery.py
Outputs go to screenshots/.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, FORMS, art, force, grow, sheet  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots")
USERS = ["razakworkemail", "alice", "ravi", "torvalds", "guido", "mei", "ada", "dev-ops", "lena", "linus", "octocat", "grace"]


def label(st, who=None):
    fid = st["lineage"][-1] if st["lineage"] else None
    return f"{(who + ': ') if who else ''}{st['name']} the {FORMS[fid]['name'] if fid else 'Runic Egg'}"


def main():
    os.makedirs(SHOTS, exist_ok=True)
    # 1. all forms (archetypes) dressed in one seed: 1 egg + 3 babies + 6 teens + 12 adults
    items = [(force("ravi", "glintling", growth=2) | {"stage": 0, "lineage": [], "evolutions": []}, "Runic Egg")]
    for fid, f in FORMS.items():
        items.append((force("ravi", fid), f"{f['name']} ({f['look']['arch']})"))
    sheet(items, os.path.join(SHOTS, "all-forms.png"), cols=6, scale=3)
    # 2. uniqueness: 12 usernames, identical care (steady commits + tidy commits for 30 days)
    sts = []
    for u in USERS:
        st = grow(u)
        sts.append((st, label(st, u)))
    sheet(sts, os.path.join(SHOTS, "unique-adults-12-usernames.png"), cols=4, scale=5)
    # 3. egg -> adult for one username
    full = grow("razakworkemail")
    line = []
    for stg in range(4):
        st = copy.deepcopy(full)
        st["stage"], st["lineage"], st["evolutions"] = stg, full["lineage"][:stg], full["evolutions"][:stg]
        st["growth"] = [5, 12, 50, 125][stg]
        line.append((st, ["Egg", "Baby", "Teen", "Adult"][stg] + (f": {FORMS[st['lineage'][-1]]['name']}" if stg else "")))
    sheet(line, os.path.join(SHOTS, "life-line-razakworkemail.png"), cols=4, scale=5)
    # 4. moods (one adult)
    M = [("happy / powered up", dict(happiness=95, hunger=10, cleanliness=95)), ("calm", dict(happiness=55, hunger=40, cleanliness=60)),
         ("sad / low energy", dict(happiness=15, hunger=55, cleanliness=45)), ("hungry", dict(happiness=50, hunger=92, cleanliness=70)),
         ("dirty", dict(happiness=50, hunger=40, cleanliness=8)), ("neglected", dict(happiness=3, hunger=100, cleanliness=0))]
    sheet([(force("razakworkemail", "nightveil_queen", stats=s), l) for l, s in M], os.path.join(SHOTS, "moods.png"), cols=3, scale=5)
    print("done")


if __name__ == "__main__":
    main()
