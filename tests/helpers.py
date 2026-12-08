"""Shared helpers for the screenshot/test scripts: grow a monster in-process, make contact sheets."""
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from git_monster import art, rules  # noqa: E402

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)


def grow(seed, days=30, per_day=3, msg="fix: tidy up", name=None, stop_stage=None):
    """Raise a monster with steady commits and return its state (no git needed)."""
    s = rules.new_state(seed, name, T0)
    commits = [(T0 + timedelta(days=d, hours=9 + i), msg) for d in range(days) for i in range(per_day)]
    rules.tick(s, commits, T0 + timedelta(days=days))
    return s


def force(seed, stage=3, stats=None, care=(0.75, 0.7), growth=None, name=None):
    """A state sitting at `stage` (1 baby, 2 teen, 3 adult) that was raised with `care` = (happiness, pace)."""
    s = rules.new_state(seed, name, T0)
    s["stage"] = stage
    s["growth"] = growth if growth is not None else [0, 10, 45, 120][stage] + 5
    s["evolutions"] = [{"at": "x", "stage": "", "happiness": care[0], "pace": care[1]} for _ in range(stage)]
    if stats:
        s["stats"].update(stats)
    return s


def png(state, path, scale=8):
    art.save_png(state, path, scale)


def sheet(states_labels, path, cols=4, scale=5, labels=True):
    """Contact sheet of sprite PNGs using Pillow."""
    from PIL import Image, ImageDraw
    cell = 64 * scale
    rows = (len(states_labels) + cols - 1) // cols
    pad = 22 if labels else 0
    im = Image.new("RGB", (cols * cell, rows * (cell + pad)), (7, 7, 15))
    d = ImageDraw.Draw(im)
    for i, (st, label) in enumerate(states_labels):
        tmp = "/tmp/_gm_cell.png"
        art.save_png(st, tmp, scale)
        c = Image.open(tmp)
        x, y = (i % cols) * cell, (i // cols) * (cell + pad)
        im.paste(c, (x, y))
        if labels:
            d.text((x + 8, y + cell + 4), label, fill=(190, 195, 240))
    im.save(path)
