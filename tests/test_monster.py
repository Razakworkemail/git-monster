"""Fast unit tests:  python3 -m unittest discover -s tests"""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hashlib
import xml.etree.ElementTree as ET
from git_monster import art, config as C, rules
from git_monster.forms import FORMS
from git_monster.genome import make_genome

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)


def commits(days, per_day, msg="add chart"):
    return [(T0 + timedelta(days=d, hours=9 + i), msg) for d in range(days) for i in range(per_day)]


class Tests(unittest.TestCase):
    def test_deterministic(self):
        a, b = rules.new_state("rg", None, T0), rules.new_state("rg", None, T0)
        for s in (a, b):
            rules.tick(s, commits(20, 3), T0 + timedelta(days=20))
        self.assertEqual(a, b)
        self.assertEqual(art.card_svg(a), art.card_svg(b))
        self.assertEqual(art.monster_svg(a), art.monster_svg(b))

    def test_stats_decay_when_ignored(self):
        s = rules.new_state("rg", None, T0)
        rules.tick(s, [], T0 + timedelta(days=5))
        self.assertGreater(s["stats"]["hunger"], 90)
        self.assertLess(s["stats"]["cleanliness"], 30)
        self.assertLess(s["stats"]["happiness"], 40)
        self.assertEqual(s["stage"], 0)        # an ignored egg doesn't hatch

    def test_commits_feed_and_are_capped(self):
        s = rules.new_state("rg", None, T0)
        s["stats"]["hunger"] = 100
        for _ in range(50):
            rules._apply_commit(s, "wip")
        self.assertEqual(s["stats"]["hunger"], 60)   # 40/day cap
        self.assertEqual(s["day"]["xp"], C.COMMIT_XP_DAILY_CAP)

    def test_tidy_commit_cleans(self):
        s = rules.new_state("rg", None, T0)
        s["stats"]["cleanliness"] = 10
        rules._apply_commit(s, "fix: typo in measure")
        self.assertEqual(s["stats"]["cleanliness"], 10 + C.SCRUB_AMOUNT)

    def test_feed_and_clean(self):
        s = rules.new_state("rg", None, T0)
        s["stats"].update(hunger=80, cleanliness=40)
        rules.feed(s, T0)
        self.assertEqual(s["stats"]["hunger"], 45)
        rules.clean(s, T0)
        self.assertEqual(s["stats"]["cleanliness"], 80)       # 40 - 5 (mess) + 45
        s["stats"]["hunger"] = 3
        self.assertIn("Not hungry", rules.feed(s, T0))
        s["stats"]["cleanliness"] = 99
        self.assertIn("sparkling", rules.clean(s, T0))

    def test_three_evolutions_on_good_care(self):
        s = rules.new_state("rg", None, T0)
        rules.tick(s, commits(30, 3, "fix: tidy up"), T0 + timedelta(days=30))
        self.assertEqual(s["stage"], 3)
        self.assertEqual(len(s["lineage"]), 3)

    def test_catching_up_in_one_go_matches_daily_ticks(self):
        a, b = rules.new_state("rg", None, T0), rules.new_state("rg", None, T0)
        rules.tick(a, commits(10, 2), T0 + timedelta(days=10))
        for d in range(1, 11):
            rules.tick(b, [c for c in commits(10, 2) if T0 + timedelta(days=d - 1) < c[0] <= T0 + timedelta(days=d)],
                       T0 + timedelta(days=d))
        self.assertEqual(a["lineage"], b["lineage"])
        self.assertAlmostEqual(a["growth"], b["growth"], places=6)

    # ---- pixel-art generator -------------------------------------------------
    def _grown(self, seed, days=30):
        s = rules.new_state(seed, None, T0)
        rules.tick(s, commits(days, 3, "fix: tidy up"), T0 + timedelta(days=days))
        return s

    def test_every_form_draws_for_many_seeds(self):
        for seed in ("a", "razakworkemail", "zz-top", "x1", "mei"):
            for fid, f in FORMS.items():
                s = rules.new_state(seed, None, T0)
                chain, p = [], fid
                while p != "egg":
                    chain.append(p)
                    p = FORMS[p]["parent"]
                s["lineage"], s["stage"] = chain[::-1], f["stage"]
                s["evolutions"] = [{"happiness": .7, "pace": .7} for _ in chain]
                for stats in ({}, {"happiness": 5, "hunger": 99, "cleanliness": 2}, {"happiness": 99, "hunger": 1, "cleanliness": 99}):
                    s["stats"].update(stats)
                    for frame in range(4):
                        px, _ = art.compose(s, frame)
                        self.assertGreater(len(px), 80, (seed, fid))
                        self.assertTrue(all(0 <= x < 64 and 0 <= y < 64 for x, y in px), (seed, fid))

    def test_usernames_give_different_monsters(self):
        users = ["razakworkemail", "alice", "ravi", "torvalds", "guido", "mei", "ada", "dev-ops", "lena", "linus", "octocat", "grace"]
        sprites, names, plans = set(), set(), set()
        for u in users:
            st = self._grown(u)
            px, _ = art.compose(st, 0)
            sprites.add(hashlib.sha256(repr(sorted(px.items())).encode()).hexdigest())
            names.add(st["name"])
            plans.add(make_genome(u)["plan"])
        self.assertEqual(len(sprites), len(users))
        self.assertEqual(len(names), len(users))
        self.assertGreaterEqual(len(plans), 3)

    def test_same_seed_same_genome_and_name_override(self):
        self.assertEqual(make_genome("rg"), make_genome("rg"))
        self.assertNotEqual(make_genome("rg")["pal"], make_genome("rg2")["pal"])
        self.assertEqual(rules.new_state("rg", "Mochi", T0)["name"], "Mochi")
        self.assertEqual(rules.new_state("rg", None, T0)["name"], make_genome("rg")["name"])

    def test_family_resemblance_same_palette_across_stages(self):
        # the palette/parts come from the seed, so every stage of one monster shares them
        s = self._grown("razakworkemail")
        self.assertEqual(s["stage"], 3)
        g = art.genome_of(s)
        for stage in (1, 2, 3):
            t = dict(s, stage=stage, lineage=s["lineage"][:stage], evolutions=s["evolutions"][:stage])
            self.assertEqual(art.genome_of(t)["pal"], g["pal"])

    def test_svg_is_valid_xml_and_crisp(self):
        s = self._grown("razakworkemail")
        for svg in (art.monster_svg(s), art.card_svg(s, "Nom nom!")):
            ET.fromstring(svg)
            self.assertIn("crispEdges", svg)

    def test_palette_is_limited(self):
        g = make_genome("razakworkemail")
        self.assertLessEqual(len(set(g["pal"].values())), 8)


if __name__ == "__main__":
    unittest.main()
