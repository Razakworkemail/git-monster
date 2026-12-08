"""Sprite sheets (made with Pillow): the 16-username uniqueness grid, one full life line, care, moods.

    python3 tests/gallery.py
Outputs go to screenshots/.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, art, force, grow, sheet, rules  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots")
USERS = ["razakworkemail", "alice", "ravi", "torvalds", "guido", "mei", "ada", "dev-ops",
         "lena", "linus", "octocat", "grace", "bob-the-builder", "zed", "sasha", "kiwi"]


def label(st, who=None):
    return f"{(who + ': ') if who else ''}{st['name']} the {rules.title_of(st)}"


def main():
    os.makedirs(SHOTS, exist_ok=True)
    # 1. uniqueness: 16 usernames, identical care (steady commits + tidy commits for 30 days)
    sts = []
    for u in USERS:
        st = grow(u)
        sts.append((st, label(st, u)))
    sheet(sts, os.path.join(SHOTS, "unique-adults-16-usernames.png"), cols=4, scale=5)
    # 2. egg -> adult for one username
    full = grow("razakworkemail")
    line = []
    for stg in range(4):
        st = copy.deepcopy(full)
        st["stage"], st["evolutions"] = stg, full["evolutions"][:stg]
        st["growth"] = [5, 12, 50, 125][stg]
        line.append((st, ["Egg", "Baby", "Teen", "Adult"][stg] + f": {rules.title_of(st)}"))
    sheet(line, os.path.join(SHOTS, "life-line-razakworkemail.png"), cols=4, scale=5)
    # 3. how care pushes the random traits (same seed, same parts, different care)
    cares = [((0.95, 0.95), "great care: bright, big, spiky"), ((0.7, 0.5), "steady care"),
             ((0.55, 0.1), "happy but slow: small, soft"), ((0.1, 0.5), "neglected: dull, hunched"),
             ((0.1, 0.1), "neglected + slow"), ((0.3, 0.95), "unhappy but fast: big, bulky, dull")]
    sheet([(force("razakworkemail", 3, care=c, stats=dict(happiness=55, hunger=40, cleanliness=70)), l) for c, l in cares], os.path.join(SHOTS, "care-changes-traits.png"), cols=3, scale=5)
    # 4. moods (one adult)
    M = [("happy / powered up", dict(happiness=95, hunger=10, cleanliness=95)), ("calm", dict(happiness=55, hunger=40, cleanliness=60)),
         ("sad / low energy", dict(happiness=15, hunger=55, cleanliness=45)), ("hungry", dict(happiness=50, hunger=92, cleanliness=70)),
         ("dirty", dict(happiness=50, hunger=40, cleanliness=8)), ("neglected", dict(happiness=3, hunger=100, cleanliness=0))]
    sheet([(force("razakworkemail", 3, stats=s), l) for l, s in M], os.path.join(SHOTS, "moods.png"), cols=3, scale=5)
    print("done")


if __name__ == "__main__":
    main()
