"""Command line interface.

    python -m git_monster init [--seed NAME] [--name NAME]
    python -m git_monster tick          # catch up with time + your commits
    python -m git_monster feed
    python -m git_monster clean
    python -m git_monster status
    python -m git_monster battle <battle-code | github-username> [--nonce N]
    python -m git_monster render        # writes output/card.svg, monster.svg (+ monster.png/.gif with Pillow)

Every command first does a `tick`, so the monster is always up to date.
Use --now "2026-12-25T09:00:00Z" to pretend it's another time (handy for testing).
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

from . import art, battle as BT, battle_config as BC, config as C, rules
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
    print(f"{state['name']} the {rules.title_of(state)} ({C.STAGES[state['stage']]})")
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
    with open(os.path.join(out_dir, "monster.svg"), "w", encoding="utf-8") as f:
        f.write(art.monster_svg(state))
    with open(os.path.join(out_dir, "card.svg"), "w", encoding="utf-8") as f:
        f.write(art.card_svg(state, caption))
    if not images:
        return
    try:
        art.save_png(state, os.path.join(out_dir, "monster.png"))
        art.save_gif(state, os.path.join(out_dir, "monster.gif"))
    except ImportError:
        pass                     # Pillow not installed: SVG output is enough


def battle(repo, state, events, a, now):
    """Fight a friend's battle code, or a wild copy of any username's monster. For fun only: codes are not anti-cheat."""
    for e in events:
        print("*", e)
    if not a.target:
        sys.exit("Who do you want to fight? Give a battle code (GM1-...) or a GitHub username.")
    if state["stage"] == 0:
        save(repo, state)
        sys.exit(f"{state['name']} is still an egg and cannot fight yet. Keep feeding it!")
    me = BT.snapshot_of_state(state)
    if BT.find_code(a.target):
        try:
            foe = BT.decode(a.target)
        except ValueError as e:
            sys.exit(str(e))
        print(f"Challenger: {foe['n']} (from a battle code, for fun: codes are not anti-cheat)")
    else:
        foe = BT.wild_snapshot(a.target, state["stage"])
        print(f"A wild version of {foe['u']}'s monster appears! (same look, average care, {C.STAGES[foe['s']]} stage)")
    res = BT.battle(me, foe, a.nonce)
    fa, fb = res["a"], res["b"]
    for f in (fa, fb):
        st = f["stats"]
        print(f"  {f['name']:<14} {f['element']:<5} {C.STAGES[f['stage']]:<5} HP {st['hp']:>3}  ATK {st['atk']:>3}  DEF {st['def']:>3}  SPD {st['spd']:>3}"
              f"  moves: {', '.join(m['name'] for m in f['moves'])}")
    print()
    names = {"a": fa["name"], "b": fb["name"]}
    last_round = 0
    for ev in res["events"]:
        if ev["round"] != last_round:
            last_round = ev["round"]
            print(f"-- round {last_round} --")
        if not ev["hit"]:
            print(f"  {names[ev['by']]} uses {ev['move']}... and misses!")
            continue
        extra = (" CRITICAL HIT!" if ev["crit"] else "") + {1: " It's super effective!", -1: " It's not very effective..."}.get(ev["eff"], "")
        extra += f" (heals {ev['heal']})" if ev["heal"] else ""
        extra += f" {names[ev['to']]} is slowed!" if ev["slow"] else ""
        print(f"  {names[ev['by']]} uses {ev['move']}: {ev['dmg']} damage.{extra}   [{fa['name']} {ev['hp_a']}/{fa['stats']['hp']}  {fb['name']} {ev['hp_b']}/{fb['stats']['hp']}]")
    won = res["winner"] == "a"
    print()
    print(f"{names[res['winner']]} wins after {res['rounds']} rounds!" + (" (time ran out: most HP left wins)" if res["timeout"] else ""))
    out = BT.apply_result(state, won)
    evo = rules.maybe_evolve(state, now)
    rec = state["battles"]
    if won:
        print(f"{state['name']} feels proud: happiness +{out['joy']}, growth +{out['xp']}." if out["rewarded"]
              else f"A win! (Daily bonus limit of {BC.REWARDED_WINS_PER_DAY} reached: no extra reward today.)")
    else:
        print(f"{state['name']} is a bit sad (happiness {out['joy']}). Care for it and try again!")
    rules.add_log(state, now, f"Battle vs {foe['n']}: {'won' if won else 'lost'}.")
    for e in evo:
        print("*", e)
    print(f"Record: {rec['wins']} win{'' if rec['wins'] == 1 else 's'}, {rec['losses']} loss{'' if rec['losses'] == 1 else 'es'}.   Your battle code (share it so friends can fight you):")
    print(BT.encode(me))
    save(repo, state)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="git-monster", description="A monster pet that lives in your git repo.")
    p.add_argument("command", choices=["init", "tick", "feed", "clean", "status", "render", "battle"])
    p.add_argument("target", nargs="?", help="battle only: a friend's battle code (GM1-...) or any GitHub username (a wild copy of their monster)")
    p.add_argument("--nonce", type=int, default=0, help="battle only: rematch number (same two monsters, a different fight)")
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
    if a.command == "battle":
        return battle(repo, state, events, a, now)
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
