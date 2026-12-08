"""Screenshot of the feed / clean interaction using the real CLI.

Raise a monster for a few days, then leave it alone for 4 days, then
status -> feed -> clean, saving a card after each step.
"""
import os, sys
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simulate import *  # noqa: F401,F403  (re-use the helpers)


def main():
    repo = make_repo("interaction")
    for d in range(6):
        for i in range(4):
            commit(repo, START + timedelta(days=d, hours=9 + i), TIDY[(d + i) % 4] if i % 2 else PLAIN[i])
    monster(repo, "init", "--seed", "razakworkemail", "--name", "Mochi", now=START)
    for d in range(6):
        monster(repo, "tick", now=START + timedelta(days=d, hours=23))
    away = START + timedelta(days=9, hours=23)           # 4 days with no commits and no care
    print(monster(repo, "status", now=away))
    monster(repo, "render", now=away)
    c_before = card(repo)
    print(monster(repo, "feed", now=away))
    c_fed = card(repo)
    print(monster(repo, "clean", now=away))
    c_clean = card(repo)
    save_sheet([c_before, c_fed, c_clean], "feed-clean-interaction.png", 1)
    print(monster(repo, "feed", now=away))               # feeding again while still peckish works too


main()
