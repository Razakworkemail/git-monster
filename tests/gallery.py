"""Render every form in the evolution tree to one picture (screenshots/all-forms.png)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from git_monster import art, config as C, rules
from git_monster.forms import FORMS
from pngtools import html_to_png

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fake_state(fid, seed="razakworkemail", happy=75, hunger=25, clean=80):
    stage = FORMS[fid]["stage"] if fid else 0
    return {"seed": seed, "name": "Demo", "form": fid, "stage": stage, "lineage": [fid] if fid else [],
            "stats": {"happiness": happy, "hunger": hunger, "cleanliness": clean}, "growth": 0}


def cell(label, st, size=150):
    return (f"<div style='display:inline-block;width:{size}px;text-align:center;color:#cfd3ff;font:12px Verdana'>"
            f"{art.monster_svg(st, size)}<div style='margin-top:-8px'>{label}</div></div>")


def main():
    rows = [("Egg", [None]), ("Babies", [f for f, d in FORMS.items() if d["stage"] == 1]),
            ("Teens", [f for f, d in FORMS.items() if d["stage"] == 2]),
            ("Adults", [f for f, d in FORMS.items() if d["stage"] == 3])]
    html = "<html><body style='margin:0;padding:14px;background:#171936;font-family:Verdana'>"
    for title, fids in rows:
        html += f"<div style='color:#ffd166;font:700 14px Verdana;margin:8px 0 0'>{title}</div>"
        for fid in fids:
            html += cell(FORMS[fid]["name"] if fid else "Egg", fake_state(fid))
    html += "</body></html>"
    html_to_png(html, os.path.join(ROOT, "screenshots", "all-forms.png"), 1000, 960)

    # moods of one form
    moods = [("happy", 90, 10, 95), ("ok", 55, 40, 60), ("sad", 20, 60, 40), ("hungry", 50, 90, 70), ("dirty", 50, 40, 10), ("neglected", 8, 98, 5)]
    html = "<html><body style='margin:0;padding:14px;background:#171936'>"
    for label, h, hu, cl in moods:
        html += cell(label, fake_state("fuzzhorn", happy=h, hunger=hu, clean=cl), 160)
    html += "</body></html>"
    html_to_png(html, os.path.join(ROOT, "screenshots", "moods.png"), 1000, 220)


if __name__ == "__main__":
    main()
