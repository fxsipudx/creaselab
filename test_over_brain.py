import unittest
from datetime import date

import numpy as np

import over_brain
from companion import ratings


class Fake:
    """Two bowlers with a planted gap of 0.5 runs a ball."""

    def __init__(self):
        rng, n = np.random.default_rng(0), 24000
        self.players = {f"p{i}": i for i in range(12)}
        self.seasons = 1
        self.day = np.arange(n) // 40 + 700000
        self.season = np.zeros(n, int)
        self.phase, self.innings = rng.integers(0, 3, n), rng.integers(0, 2, n)
        self.bat, self.bowl = rng.integers(0, 6, n), rng.integers(6, 12, n)
        self.runs = rng.normal(1.3, 1.5, n) + np.where(self.bowl == 6, 0.25, 0) - np.where(self.bowl == 7, 0.25, 0)
        self.out = (rng.random(n) < 0.05).astype(float)


class Brain(unittest.TestCase):
    def test_ratings_recover_a_planted_gap_and_ignore_later_balls(self):
        b = Fake()
        day = "1919-01-01"  # falls inside the made-up balls
        r = ratings.fit(b, day)
        gap = r["bowl_runs"][6].mean() - r["bowl_runs"][7].mean()
        self.assertAlmostEqual(gap, 0.5, delta=0.15)
        later = b.day >= date.fromisoformat(day).toordinal()
        self.assertTrue(later.any() and not later.all())
        b.runs[later] += 100
        np.testing.assert_allclose(ratings.fit(b, day)["bowl_runs"], r["bowl_runs"])

    def test_unknown_player_gets_the_newcomer_value(self):
        r = ratings.fit(Fake(), "1919-01-01")
        self.assertEqual(over_brain.look(r, "bowl_runs", "nobody", 2), over_brain.NEW["bowl_runs"])

    def test_bowling_kinds(self):
        for text, want in {
            "Right-arm fast-medium": 0, "Left-arm fast": 1, "Right-arm offbreak": 2, "Legbreak googly": 3,
            "Slow left-arm orthodox": 4, "Left-arm wrist-spin": 5, "": None,
        }.items():
            self.assertEqual(ratings.kind(text), want, text)

    def test_match_up_fit_finds_a_planted_weakness(self):
        b = Fake()
        hand, sort = np.zeros(12, int), np.array([0] * 6 + [0, 0, 0, 4, 4, 4])
        hand[:2] = 1  # two left-handers, who punish left-arm spin
        bad = (hand[b.bat] == 1) & (sort[b.bowl] == 4)
        b.runs = b.runs + 0.6 * bad
        k = ratings.fit(b, "1930-01-01", style=(hand, sort))["kind_runs"]
        self.assertGreater((k[4, 1] - k[4, 0]).mean() - (k[0, 1] - k[0, 0]).mean(), 0.2)


if __name__ == "__main__":
    unittest.main()
