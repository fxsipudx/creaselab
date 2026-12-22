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


if __name__ == "__main__":
    unittest.main()
