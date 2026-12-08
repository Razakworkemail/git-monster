"""Fast unit tests:  python3 -m unittest discover -s tests"""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from git_monster import art, config as C, rules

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


if __name__ == "__main__":
    unittest.main()
