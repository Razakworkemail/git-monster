"""Battle unit tests:  python3 -m unittest discover -s tests"""
import copy
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from git_monster import battle as BT, battle_config as B, rules  # noqa: E402
from helpers import T0, force  # noqa: E402

GOOD = dict(hu=15, cl=90, ha=90, rh=85, rp=80)
BAD = dict(hu=85, cl=15, ha=15, rh=20, rp=20)
AVG = dict(hu=40, cl=60, ha=55, rh=55, rp=50)


def snap(seed, stage=3, care=AVG, name=None):
    return {"v": 1, "u": seed, "n": name or seed, "s": stage, **care}


def winrate(a, b, n=300):
    return sum(BT.battle(a, b, i)["winner"] == "a" for i in range(n)) / n


class BattleTests(unittest.TestCase):
    def test_fight_is_deterministic_and_rematch_differs(self):
        a, b = snap("octocat"), snap("torvalds")
        r1, r2 = BT.battle(a, b, 0), BT.battle(a, b, 0)
        self.assertEqual(r1["events"], r2["events"])
        self.assertTrue(any(BT.battle(a, b, n)["events"] != r1["events"] for n in range(1, 6)))

    def test_every_fight_ends_with_a_ko_or_timeout_and_valid_events(self):
        for i in range(60):
            r = BT.battle(snap(f"user{i}"), snap(f"foe{i}", 1 + i % 3), i)
            last = r["events"][-1]
            self.assertTrue(last["hp_a"] <= 0 or last["hp_b"] <= 0 or r["timeout"])
            self.assertLessEqual(r["rounds"], B.MAX_ROUNDS)
            for ev in r["events"]:
                self.assertGreaterEqual(min(ev["hp_a"], ev["hp_b"]), 0)
                self.assertEqual(ev["dmg"] == 0, not ev["hit"])

    def test_stats_move_counts_and_elements(self):
        seen = set()
        for i in range(200):
            f = BT.make_fighter(snap(f"user{i}"))
            seen.add(f["element"])
            self.assertTrue(B.MIN_MOVES <= len(f["moves"]) <= B.MAX_MOVES)
            self.assertEqual(len({m["name"] for m in f["moves"]}), len(f["moves"]))
            self.assertTrue(all(v >= 1 for v in f["stats"].values()))
        self.assertEqual(seen, set(B.ELEMENTS))

    def test_traits_give_their_moves(self):
        from git_monster.genome import make_genome
        found = {}
        for i in range(400):
            g = make_genome(f"user{i}")
            cands = BT.move_candidates(g)
            if g["top"] in ("horns", "ram"):
                self.assertIn("Gore", cands)
            if g["wings"] == "bat":
                self.assertIn("Dive", cands)
            if g["arms"] == "tentacle":
                self.assertIn("Bind", cands)
            if g["tail"] == "flame":
                self.assertIn("Beam", cands)
            found.update({m: 1 for m in cands})
        self.assertTrue({"Gore", "Dive", "Bind", "Beam"} <= set(found))

    def test_care_and_stage_matter(self):
        self.assertGreater(winrate(snap("octocat", 3, GOOD), snap("octocat", 3, BAD)), 0.9)    # same monster, care is the only difference
        self.assertGreater(winrate(snap("a1", 3, AVG), snap("b1", 1, AVG)), 0.98)             # adult beats baby
        self.assertLess(winrate(snap("a1", 1, GOOD), snap("b1", 3, BAD)), 0.02)               # a baby is a heavy underdog

    def test_type_triangle(self):
        by = {}
        for i in range(300):
            by.setdefault(BT.make_fighter(snap(f"user{i}"))["element"], []).append(f"user{i}")
        for att, dfn in B.BEATS.items():
            wins = sum(BT.battle(snap(a), snap(d), j)["winner"] == "a" for j, (a, d) in enumerate(zip(by[att][:40], by[dfn][:40])))
            self.assertGreater(wins / 40, 0.65, att)

    def test_codes_roundtrip(self):
        s = snap("octocat", 2, GOOD, name='Rex "the" \\ 🙂')
        code = BT.encode(s)
        self.assertEqual(BT.decode(code), s)
        self.assertEqual(BT.decode(f"Fight me https://x.github.io/git-monster/?b={code}&z=1 ok"), s)
        self.assertTrue(code.startswith("GM1-"))
        # base64url can contain '-': make sure such codes still decode
        for i in range(60):
            c = BT.encode(snap(f"user{i}", name=f"N{'-' * (i % 4)}x"))
            self.assertEqual(BT.decode(c)["u"], f"user{i}")

    def test_bad_codes_get_friendly_errors(self):
        good = BT.encode(snap("octocat"))
        flipped = good[:-1] + ("0" if good[-1] != "0" else "1")
        for bad in ("", "hello", "GM1-", "GM1-abc-deadbeef", flipped, good[:15] + good[16:], BT.encode({**snap("octocat"), "ha": 500}),
                    BT.encode({**snap("octocat"), "s": 0})):
            with self.assertRaises(ValueError) as cm:
                BT.decode(bad)
            self.assertTrue(len(str(cm.exception)) > 10)

    def test_wild_snapshot_matches_stage_and_normalises_name(self):
        w = BT.wild_snapshot("  @TorValds ", 2)
        self.assertEqual((w["u"], w["s"]), ("torvalds", 2))
        self.assertEqual(BT.decode(BT.encode(w)), w)

    def test_rewards_are_capped_per_day(self):
        s = force("octocat", 3, stats={"happiness": 50})
        s["day"] = {"date": "2026-12-08", "food": 0, "scrub": 0, "xp": 0.0}
        growth0 = s["growth"]
        outs = [BT.apply_result(s, True) for _ in range(B.REWARDED_WINS_PER_DAY + 2)]
        self.assertEqual([o["rewarded"] for o in outs], [True] * B.REWARDED_WINS_PER_DAY + [False, False])
        self.assertEqual(s["battles"]["wins"], B.REWARDED_WINS_PER_DAY + 2)
        self.assertEqual(s["growth"], growth0 + B.WIN_XP * B.REWARDED_WINS_PER_DAY)
        self.assertEqual(s["stats"]["happiness"], 50 + B.WIN_JOY * B.REWARDED_WINS_PER_DAY)
        BT.apply_result(s, False)
        self.assertEqual(s["battles"]["losses"], 1)
        self.assertEqual(s["stats"]["happiness"], 50 + B.WIN_JOY * B.REWARDED_WINS_PER_DAY - B.LOSS_SADNESS)
        rules.tick(s, [], T0.replace(year=2026, month=12, day=10))          # a new day resets the allowance
        self.assertNotIn("battle_wins", s["day"])

    def test_cli_battle(self):
        env = dict(os.environ, PYTHONPATH=ROOT)
        with tempfile.TemporaryDirectory() as d:
            run = lambda *a: subprocess.run([sys.executable, "-m", "git_monster", *a, "--dir", d, "--now", "2027-01-20T00:00:00Z"],
                                            env=env, capture_output=True, text=True)
            self.assertEqual(run("init", "--seed", "octocat").returncode, 0)
            r = run("battle", "torvalds")
            self.assertNotEqual(r.returncode, 0)                                  # still an egg
            self.assertIn("egg", r.stdout + r.stderr)
            state = rules.new_state("octocat", None, T0)
            rules.tick(state, [], T0.replace(year=2027, month=1, day=20))
            import json
            os.makedirs(os.path.join(d, ".git-monster"), exist_ok=True)
            with open(os.path.join(d, ".git-monster", "state.json"), "w") as f:
                json.dump(state, f)
            r = run("battle", "torvalds")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("wins after", r.stdout)
            self.assertRegex(r.stdout, r"Record: \d+ wins?, \d+ loss(es)?\.")
            code = [ln for ln in r.stdout.splitlines() if ln.startswith("GM1-")][0]
            r2 = run("battle", code, "--nonce", "1")
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("Challenger", r2.stdout)
            self.assertNotEqual(run("battle", "GM1-abc-deadbeef").returncode, 0)


if __name__ == "__main__":
    unittest.main()
