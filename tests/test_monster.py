"""Fast unit tests:  python3 -m unittest discover -s tests"""
import os, sys, unittest
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hashlib
import xml.etree.ElementTree as ET
from git_monster import art, config as C, rules
from git_monster.genome import make_genome, genome_distance, title_for, make_name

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
        self.assertEqual(len(s["evolutions"]), 3)
        self.assertEqual([e["stage"] for e in s["evolutions"]], ["baby", "teen", "adult"])
        self.assertNotIn("lineage", s)             # no fixed forms any more

    def test_evolution_thresholds(self):
        s = rules.new_state("rg", None, T0)
        for g, stage in ((9.9, 0), (10, 1), (44.9, 1), (45, 2), (120, 3)):
            s["growth"] = g
            rules.maybe_evolve(s, T0)
            self.assertEqual(s["stage"], stage)

    def test_catching_up_in_one_go_matches_daily_ticks(self):
        a, b = rules.new_state("rg", None, T0), rules.new_state("rg", None, T0)
        rules.tick(a, commits(10, 2), T0 + timedelta(days=10))
        for d in range(1, 11):
            rules.tick(b, [c for c in commits(10, 2) if T0 + timedelta(days=d - 1) < c[0] <= T0 + timedelta(days=d)],
                       T0 + timedelta(days=d))
        self.assertEqual(a["evolutions"], b["evolutions"])
        self.assertAlmostEqual(a["growth"], b["growth"], places=6)

    # ---- pixel-art generator -------------------------------------------------
    def _grown(self, seed, days=30):
        s = rules.new_state(seed, None, T0)
        rules.tick(s, commits(days, 3, "fix: tidy up"), T0 + timedelta(days=days))
        return s

    def test_every_stage_and_mood_draws_for_many_seeds(self):
        for i in range(40):
            seed = f"seed-{i}"
            for stage in (0, 1, 2, 3):
                s = rules.new_state(seed, None, T0)
                s["stage"] = stage
                s["evolutions"] = [{"happiness": .7, "pace": .7} for _ in range(stage)]
                for stats in ({}, {"happiness": 5, "hunger": 99, "cleanliness": 2}, {"happiness": 99, "hunger": 1, "cleanliness": 99}):
                    s["stats"].update(stats)
                    for frame in range(4):
                        px, _ = art.compose(s, frame)
                        self.assertGreater(len(px), 60, (seed, stage))
                        self.assertTrue(all(0 <= x < 64 and 0 <= y < 64 for x, y in px), (seed, stage))

    def test_care_range_draws(self):
        for happy in (0.0, 0.3, 0.6, 1.0):
            for pace in (0.0, 0.5, 1.0):
                for seed in ("a", "b", "c", "d"):
                    s = rules.new_state(seed, None, T0)
                    s["stage"] = 3
                    s["evolutions"] = [{"happiness": happy, "pace": pace}] * 3
                    px, _ = art.compose(s, 0)
                    self.assertGreater(len(px), 100)

    def test_usernames_give_different_monsters(self):
        users = [f"user{i}" for i in range(40)]
        sprites, names, gens = set(), set(), {}
        for u in users:
            st = self._grown(u, days=30)
            px, _ = art.compose(st, 0)
            sprites.add(hashlib.sha256(repr(sorted(px.items())).encode()).hexdigest())
            names.add(st["name"])
            gens[u] = make_genome(u)
        self.assertEqual(len(sprites), len(users))
        self.assertGreaterEqual(len(names), 38)             # a name can collide now and then, never many
        # variety guard: no two usernames may be near-duplicates (>= 5 differing parts/hue)
        worst = min(genome_distance(gens[a], gens[b]) for i, a in enumerate(users) for b in users[i + 1:])
        self.assertGreaterEqual(worst, 5.0)

    def test_silhouettes_are_not_clones(self):
        users = [f"user{i}" for i in range(30)]
        sil = {}
        for u in users:
            s = rules.new_state(u, None, T0)
            s["stage"], s["evolutions"] = 3, [{"happiness": .7, "pace": .7}] * 3
            px, _ = art.compose(s, 0)
            sil[u] = set(px)
        for i, a in enumerate(users):
            for b in users[i + 1:]:
                iou = len(sil[a] & sil[b]) / len(sil[a] | sil[b])
                self.assertLess(iou, 0.93, (a, b))

    def test_care_pushes_traits(self):
        from git_monster.creature import traits_for
        mood = {"sad": False}
        good = traits_for(3, {"happiness": .95, "pace": .95}, mood)
        bad = traits_for(3, {"happiness": .05, "pace": .05}, mood)
        self.assertGreater(good["shine"], bad["shine"])
        self.assertGreater(bad["neglect"], good["neglect"])
        self.assertGreater(bad["hunch"], good["hunch"])
        self.assertGreater(good["bulk"], bad["bulk"])
        self.assertGreater(good["spike"], bad["spike"])
        self.assertGreater(good["fill"], bad["fill"])
        # same seed, same parts: only size/colour/posture change
        sa = rules.new_state("rg", None, T0)
        sa["stage"] = 3
        sb = dict(sa)
        sa["evolutions"] = [{"happiness": .95, "pace": .95}] * 3
        sb["evolutions"] = [{"happiness": .05, "pace": .05}] * 3
        self.assertNotEqual(art.compose(sa, 0)[0], art.compose(sb, 0)[0])
        self.assertEqual(art.genome_of(sa), art.genome_of(sb))

    def test_titles_and_names_are_seeded(self):
        self.assertEqual(title_for("rg", 3, .9), title_for("rg", 3, .9))
        self.assertNotEqual(title_for("rg", 1, .9).split()[-1] + title_for("rg", 3, .9).split()[-1], "")
        self.assertEqual(title_for("rg", 0), "Runic Egg")
        self.assertEqual(make_name("rg"), make_name("rg"))
        s = self._grown("rg")
        self.assertEqual(rules.title_of(s), title_for("rg", 3, s["evolutions"][2]["happiness"]))

    def test_same_seed_same_genome_and_name_override(self):
        self.assertEqual(make_genome("rg"), make_genome("rg"))
        self.assertNotEqual(make_genome("rg")["hue"], make_genome("rg2")["hue"])
        self.assertEqual(rules.new_state("rg", "Mochi", T0)["name"], "Mochi")
        self.assertEqual(rules.new_state("rg", None, T0)["name"], make_genome("rg")["name"])
        self.assertEqual(make_genome("rg")["seed"], "rg")

    def test_family_resemblance_same_genome_across_stages(self):
        # the parts and colours come from the seed, so every stage of one monster shares them
        s = self._grown("razakworkemail")
        self.assertEqual(s["stage"], 3)
        g = art.genome_of(s)
        for stage in (0, 1, 2, 3):
            t = dict(s, stage=stage, evolutions=s["evolutions"][:stage])
            self.assertEqual(art.genome_of(t), g)

    def test_svg_is_valid_xml_and_crisp(self):
        s = self._grown("razakworkemail")
        for svg in (art.monster_svg(s), art.card_svg(s, "Nom nom!")):
            ET.fromstring(svg)
            self.assertIn("crispEdges", svg)

    def test_palette_is_limited(self):
        from git_monster.genome import palette
        for seed in ("rg", "a", "b"):
            for dull, shine in ((0, 0), (1, 0), (0, 1)):
                self.assertEqual(len(palette(make_genome(seed), dull, shine)), 8)
        s = self._grown("razakworkemail")
        s["stats"].update(happiness=50, hunger=30, cleanliness=70)            # calm: no aura or particles
        px, info = art.compose(s, 0)
        # nearly every sprite pixel colour comes from the 8-colour palette (+ ground shadow)
        pal = set(info["pal"].values())
        in_pal = sum(1 for c in px.values() if c in pal)
        self.assertGreater(in_pal / len(px), 0.9)

    def test_hatched_monsters_have_no_stray_dots(self):
        """Every body pixel is joined to the main sprite (aura particles aside): no loose dark/lit specks."""
        for seed in ("a", "b", "razakworkemail", "zed"):
            s = rules.new_state(seed, None, T0)
            s["stage"], s["evolutions"] = 3, [{"happiness": .7, "pace": .7}] * 3
            s["stats"].update(happiness=50, hunger=30, cleanliness=70)        # calm: no aura/particles
            px, info = art.compose(s, 0)
            pts = {p for p, c in px.items() if c != "#05050c" and p[1] < 61}
            seen, stack, comps = set(), [], 0
            for p in sorted(pts):
                if p in seen:
                    continue
                comps += 1
                seen.add(p)
                stack = [p]
                while stack:
                    x, y = stack.pop()
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            q = (x + dx, y + dy)
                            if q in pts and q not in seen:
                                seen.add(q)
                                stack.append(q)
            self.assertLessEqual(comps, 3, (seed, comps))             # body (+ at most a floating halo / blade)


if __name__ == "__main__":
    unittest.main()
