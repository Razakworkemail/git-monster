"""How varied are the monsters? Prints stats for N random usernames and the closest pairs.

    python3 tests/variety.py [N]

Two measures:
  * genome distance: how many discrete parts differ (+ colour hue) between two monsters
  * silhouette overlap (IoU) of the finished adult sprites: 1.0 would be a clone
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import force, art  # noqa: E402
from git_monster.genome import make_genome, genome_distance  # noqa: E402


def silhouette(user):
    st = force(user, 3, stats=dict(happiness=60, hunger=30, cleanliness=70))
    px, _ = art.compose(st, 0)
    return {p for p, c in px.items() if c and p[1] < 61}


def closest_pairs(users, k=5):
    gs = {u: make_genome(u) for u in users}
    sil = {u: silhouette(u) for u in users}
    rows = []
    for i, a in enumerate(users):
        for b in users[i + 1:]:
            iou = len(sil[a] & sil[b]) / max(1, len(sil[a] | sil[b]))
            rows.append((genome_distance(gs[a], gs[b]), iou, a, b))
    return sorted(rows)[:k], max(r[1] for r in rows), min(r[0] for r in rows)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    users = [f"user{i}" for i in range(n)]
    close, worst_iou, min_gd = closest_pairs(users)
    print(f"{n} usernames, {n * (n - 1) // 2} pairs. Smallest genome distance: {min_gd:.1f}   most-overlapping silhouettes: IoU {worst_iou:.2f}")
    print("closest pairs (genome distance, silhouette IoU):")
    for gd, iou, a, b in close:
        print(f"  {a:>8} / {b:<8}  {gd:5.1f}  {iou:.2f}")
