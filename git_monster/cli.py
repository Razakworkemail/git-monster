"""Command line interface.

    python -m git_monster init [--seed NAME] [--name NAME]
    python -m git_monster tick          # catch up with time + your commits
    python -m git_monster feed
    python -m git_monster clean
    python -m git_monster status
    python -m git_monster render        # writes output/card.svg, monster.svg (+ monster.png/.gif with Pillow)

Every command first does a `tick`, so the monster is always up to date.
Use --now "2026-12-25T09:00:00Z" to pretend it's another time (handy for testing).
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

from . import art, config as C, rules
from .forms import FORMS
from .gitdata import commits_between


def _now(arg):
    arg = arg or os.environ.get("GIT_MONSTER_NOW")
    return rules.parse_iso(arg) if arg else datetime.now(timezone.utc).replace(microsecond=0)


def _path(repo):
    return os.path.join(repo, C.STATE_DIR, C.STATE_FILE)


def load(repo):
    try:
        with open(_path(repo)) as f:
            return json.load(f)
    except FileNotFoundError:
        sys.exit("No monster here yet. Run: python -m git_monster init")


def save(repo, state):
    os.makedirs(os.path.join(repo, C.STATE_DIR), exist_ok=True)
    with open(_path(repo), "w") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def bar(v, good_high=True):
    n = round(v / 10)
    return "█" * n + "░" * (10 - n) + f" {v:5.1f}"


def show(state):
    s = state["stats"]
    fid = rules.form_of(state)
    what = f"{FORMS[fid]['name']} ({C.STAGES[state['stage']]})" if fid else "Egg"
    print(f"{state['name']} the {what}")
    print(f"  Happiness   {bar(s['happiness'])}")
    print(f"  Hunger      {bar(s['hunger'])}   (lower is better)")
    print(f"  Cleanliness {bar(s['cleanliness'])}")
    if state["stage"] < len(C.STAGES) - 1:
        print(f"  Growth      {state['growth']:.1f} / {C.GROWTH_AT[state['stage'] + 1]} to {C.STAGES[state['stage'] + 1]}")
    else:
        print(f"  Growth      {state['growth']:.1f} (fully grown)")
    md = rules.mood(state)
    needs = [m for m, k in (("hungry (try: feed)", "hungry"), ("dirty (try: clean)", "dirty"), ("sad", "sad")) if md[k]]
    if needs:
        print(f"  {state['name']} is " + " and ".join(needs) + "!")


def sync(repo, state, now, watch):
    """Replay time and commits up to `now`. Returns event strings."""
    since = rules.parse_iso(state["last_tick"])
    commits = []
    for r in watch:
        commits += commits_between(r, since, now)
    return rules.tick(state, commits, now)


def render(repo, state, out_dir, caption="", images=False):
    """Write the animated pixel SVG + status card, and a PNG and GIF of the sprite if Pillow is installed."""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "monster.svg"), "w") as f:
        f.write(art.monster_svg(state))
    with open(os.path.join(out_dir, "card.svg"), "w") as f:
        f.write(art.card_svg(state, caption))
    if not images:
        return
    try:
        art.save_png(state, os.path.join(out_dir, "monster.png"))
        art.save_gif(state, os.path.join(out_dir, "monster.gif"))
    except ImportError:
        pass                     # Pillow not installed: SVG output is enough


def main(argv=None):
    p = argparse.ArgumentParser(prog="git-monster", description="A monster pet that lives in your git repo.")
    p.add_argument("command", choices=["init", "tick", "feed", "clean", "status", "render"])
    p.add_argument("--dir", default=".", help="repo that holds the monster (default: current directory)")
    p.add_argument("--watch", action="append", help="repo(s) whose commits feed it (default: --dir). Repeatable.")
    p.add_argument("--seed", help="init only: seed for its looks and evolutions (default: your folder name)")
    p.add_argument("--name", help="init only: name your monster")
    p.add_argument("--out", help="render output folder (default: <dir>/output)")
    p.add_argument("--now", help='pretend the time is this, e.g. "2026-12-25T09:00:00Z"')
    a = p.parse_args(argv)
    repo, now = os.path.abspath(a.dir), _now(a.now)
    watch = [os.path.abspath(w) for w in (a.watch or [repo])]

    if a.command == "init":
        if os.path.exists(_path(repo)):
            sys.exit("A monster already lives here (.git-monster/state.json).")
        seed = a.seed or os.path.basename(repo)
        state = rules.new_state(seed, a.name, now)
        save(repo, state)
        print(f"An egg appeared! Its name is {state['name']}. (seed: {seed})")
        return 0

    state = load(repo)
    events = sync(repo, state, now, watch)
    msg = ""
    if a.command == "feed":
        msg = rules.feed(state, now)
    elif a.command == "clean":
        msg = rules.clean(state, now)
    for e in events:
        print("*", e)
    if msg:
        print(msg)
    save(repo, state)
    if a.command in ("status", "feed", "clean", "tick"):
        show(state)
    if a.command == "render" or a.command in ("feed", "clean", "tick"):
        render(repo, state, a.out or os.path.join(repo, "output"), msg, images=(a.command == "render"))
    return 0
