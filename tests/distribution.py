"""How much does care matter? Roll 5000 different seeds through the whole evolution
tree for three styles of care and print how often each adult form appears.

    python3 tests/distribution.py
"""
import os, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from git_monster.rules import choose_form
from git_monster.forms import FORMS

PROFILES = {                      # (average happiness, growth pace) held for the whole life
    "great care (happy .9, pace .9)": (0.9, 0.9),
    "pampered but no commits (happy .9, pace .45)": (0.9, 0.45),
    "messy middle (happy .5, pace .5)": (0.5, 0.5),
    "neglect (happy .15, pace .15)": (0.15, 0.15),
}

for label, (h, p) in PROFILES.items():
    adults = Counter()
    n = 5000
    for i in range(n):
        seed, parent = f"user{i}", "egg"
        for stage in (1, 2, 3):
            parent, _ = choose_form(seed, stage, parent, h, p)
        adults[parent] += 1
    top = ", ".join(f"{FORMS[f]['name']} {c / n:.0%}" for f, c in adults.most_common(5))
    print(f"{label}\n   top adults: {top}   ({len(adults)} different adult forms seen)")
