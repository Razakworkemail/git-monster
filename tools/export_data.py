"""Export the shared data (trait pools, shape profiles, game numbers...) from the Python package
to docs/data.json, so the browser version and the CLI use exactly the same tables.

    python3 tools/export_data.py          # rewrite docs/data.json
    python3 tools/export_data.py --check  # exit 1 if docs/data.json is out of date
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from git_monster import battle_config as BC, config as C, creature as CR, effects as FX, genome as G, sprite as SP  # noqa: E402

OUT = os.path.join(ROOT, "docs", "data.json")


def _jsonable(v):
    """JSON has no tuples and only string keys (the battle tables use int stage keys)."""
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return v


def build():
    return {
        "pools": {k: getattr(G, k) for k in ("TORSOS", "HEADS", "EYE_COUNTS", "EYE_STYLES", "MOUTHS", "TOPS", "SIDES", "ARMS",
                                             "LEGS", "WINGS", "TAILS", "ARMOURS", "MARKINGS", "HARMONIES", "FX", "HORN_TONES")},
        "names": {"N_START": G.N_START, "N_MID": G.N_MID, "N_END": G.N_END, "T_ADJ": G.T_ADJ,
                  "T_NOUN": {str(k): v for k, v in G.T_NOUN.items()}},
        "creature": {"TORSO_PROF": CR.TORSO_PROF, "HEAD_PROF": CR.HEAD_PROF, "HEAD_AR": CR.HEAD_AR, "LEG_H": CR.LEG_H,
                     "TOP_H": CR.TOP_H, "STAGE_BASE": {str(k): v for k, v in CR.STAGE_BASE.items()}},
        "ramps": {"RAMPS": SP.RAMPS, "HORN_RAMPS": SP.HORN_RAMPS},
        "effects": {"BUBBLE": FX.BUBBLE, "GRIME": FX.GRIME, "FLY": FX.FLY, "FLYWING": FX.FLYWING, "STINK": FX.STINK,
                    "TEAR": FX.TEAR, "RED": FX.RED, "WHITE": FX.WHITE, "BG": FX.BG},
        "config": {k: getattr(C, k) for k in dir(C) if k.isupper() and not k.startswith("STATE_")},
        "battle": {k: _jsonable(getattr(BC, k)) for k in dir(BC) if k.isupper()},
    }


def dump(data):
    return json.dumps(data, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    text = dump(build())
    if "--check" in sys.argv:
        ok = os.path.exists(OUT) and open(OUT).read() == text
        print("docs/data.json is up to date" if ok else "docs/data.json is OUT OF DATE: run python3 tools/export_data.py")
        sys.exit(0 if ok else 1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(text)
    print("wrote", OUT, len(text), "bytes")
