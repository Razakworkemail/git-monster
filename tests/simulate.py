"""End-to-end test: build sample git repos, run the real CLI over simulated weeks of
"good care" and "neglect", and save screenshots of each evolution.

    python3 tests/simulate.py

Everything uses the public CLI (python -m git_monster ... --now <fake time>), so
this exercises exactly what you would run yourself. Sample repos live in /tmp.
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from pngtools import html_to_png  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots")
START = datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)
TIDY = ["fix: off-by-one in report totals", "refactor: split data loader", "test: add dashboard checks", "docs: update README"]
PLAIN = ["add new chart", "wip", "update measures", "more work", "new feature"]


def fmt(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def monster(repo, *args, now=None):
    cmd = [sys.executable, "-m", "git_monster", *args, "--dir", repo]
    if now:
        cmd += ["--now", fmt(now)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    return r.stdout


def state(repo):
    with open(os.path.join(repo, ".git-monster", "state.json")) as f:
        return json.load(f)


def make_repo(name):
    path = f"/tmp/gm-sample/{name}"
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path)
    subprocess.run(["git", "init", "-q", path], check=True)
    subprocess.run(["git", "-C", path, "config", "user.email", "rg@example.com"], check=True)
    subprocess.run(["git", "-C", path, "config", "user.name", "RG"], check=True)
    return path


def commit(repo, when, msg):
    env = dict(os.environ, GIT_AUTHOR_DATE=fmt(when), GIT_COMMITTER_DATE=fmt(when))
    subprocess.run(["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", msg], check=True, env=env)


def snapshot_html(cards, cols=2):
    cells = "".join(f"<div style='margin:6px'>{c}</div>" for c in cards)
    return (f"<html><head><meta charset='utf-8'></head><body style='margin:0;padding:10px;background:#02020a'>"
            f"<div style='display:grid;grid-template-columns:repeat({cols},580px)'>{cells}</div></body></html>")


def card(repo):
    with open(os.path.join(repo, "output", "card.svg"), encoding="utf-8") as f:
        return f.read()


def run_scenario(name, seed, days, commits_per_day, tidy_every, care, label):
    """commits_per_day(d) -> int, tidy_every: every Nth commit is a tidy one (0 = never),
    care: 'good' (feed/clean when needed), 'hand' (feed+clean daily, no commits), 'none'."""
    repo = make_repo(name)
    n = 0
    for d in range(days):
        for i in range(commits_per_day(d)):
            n += 1
            msg = TIDY[n % 4] if tidy_every and n % tidy_every == 0 else PLAIN[n % 5]
            commit(repo, START + timedelta(days=d, hours=9 + i), msg)
    monster(repo, "init", "--seed", seed, now=START)
    cards, captions, last_stage = [card_after(repo, START)], ["day 0"], 0
    for d in range(days):
        for hour in (12, 20):
            now = START + timedelta(days=d, hours=hour)
            if care == "good":
                s = monster_stats(repo, now)
                if s["hunger"] >= 50:
                    monster(repo, "feed", now=now)
                if s["cleanliness"] <= 60:
                    monster(repo, "clean", now=now)
            elif care == "hand":
                if hour == 12:
                    monster(repo, "feed", now=now)
                else:
                    monster(repo, "clean", now=now)
        now = START + timedelta(days=d, hours=23)
        monster(repo, "tick", now=now)
        st = state(repo)
        if st["stage"] != last_stage:
            last_stage = st["stage"]
            cards.append(card(repo))
            captions.append(f"day {d}")
    # final card
    final = card(repo)
    st = state(repo)
    for e in st["evolutions"]:
        print(f"    {e['at']} -> {e['stage']:<6} happiness {e['happiness']:.2f} pace {e['pace']:.2f}")
    print(f"[{name}] seed={seed} {days}d -> stage {st['stage']} growth {st['growth']:.1f} "
          f"stats { {k: round(v) for k, v in st['stats'].items()} }")
    if st["stage"] != last_stage or len(cards) == 1:
        cards.append(final)
    return repo, cards, st


def titles(st):
    from git_monster import rules
    return [rules.title_at(st, i) for i in range(1, st['stage'] + 1)]


def monster_stats(repo, now):
    monster(repo, "tick", now=now)
    return state(repo)["stats"]


def card_after(repo, now):
    monster(repo, "render", now=now)
    return card(repo)


def save_sheet(cards, fname, cols=2):
    rows = (len(cards) + cols - 1) // cols
    html_to_png(snapshot_html(cards, cols), os.path.join(SHOTS, fname), cols * 592 + 20, rows * 312 + 20)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    results = {}
    # 1. Good care: daily commits, tidy commits, feed/clean when needed
    repo, cards, st = run_scenario("good-care", "razakworkemail", 30, lambda d: 3, 3, "good", "good")
    save_sheet(cards, "evolution-good-care.png"); results["good"] = titles(st)
    # 2. Neglect: one commit every 4th day, never fed or cleaned
    repo, cards, st = run_scenario("neglect", "razakworkemail", 60, lambda d: 1 if d % 4 == 0 else 0, 0, "none", "neglect")
    save_sheet(cards, "evolution-neglect.png"); results["neglect"] = titles(st)
    # 2b. Abandoned: 3 days of enthusiastic commits, then never touched again
    repo, cards, st = run_scenario("abandoned", "razakworkemail", 130, lambda d: 4 if d < 3 else 0, 0, "none", "abandoned")
    save_sheet(cards, "evolution-abandoned.png"); results["abandoned"] = titles(st)
    # 3. Pampered but lazy: no commits at all; RG feeds and cleans by hand every day
    repo, cards, st = run_scenario("pampered", "razakworkemail", 40, lambda d: 0, 0, "hand", "hand")
    save_sheet(cards, "evolution-pampered-no-commits.png"); results["pampered"] = titles(st)
    # 4. Workaholic: lots of commits but never any tidy ones and never cleans
    repo, cards, st = run_scenario("workaholic", "razakworkemail", 40, lambda d: 6, 0, "none", "work")
    save_sheet(cards, "evolution-workaholic-never-cleans.png"); results["workaholic"] = titles(st)
    # 5. Same good care, different seed -> different monster (colour and maybe form)
    for seed in ("alice", "bob-the-builder", "zed"):
        repo, cards, st = run_scenario("good-" + seed, seed, 30, lambda d: 3, 3, "good", "good")
        results["good:" + seed] = titles(st)
        save_sheet([cards[-1]], f"seed-{seed}.png", 1)
    # 6. Neglect with other seeds: the same bad care can still roll different monsters
    for seed in ("alice", "zed"):
        repo, cards, st = run_scenario("neglect-" + seed, seed, 80, lambda d: 1 if d % 4 == 0 else 0, 0, "none", "neglect")
        results["neglect:" + seed] = titles(st)
        save_sheet(cards, f"evolution-neglect-seed-{seed}.png")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
