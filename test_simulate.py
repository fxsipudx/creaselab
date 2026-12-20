import json
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

from eras import Pool, regime
from simulate import bowling_plan, forecast, play


class SimulatorTests(unittest.TestCase):
    def test_rule_boundaries(self):
        self.assertEqual([regime(f"{year}-04-01") for year in range(2022, 2027)],
                         [0, 2023, 2024, 2025, 2025])

    def test_bowling_limits(self):
        plan = bowling_plan(np.arange(33).reshape(11, 3))
        self.assertEqual(len(plan), 20)
        self.assertEqual(max(Counter(plan).values()), 4)
        self.assertTrue(all(a != b for a, b in zip(plan, plan[1:])))

    def test_innings_endings(self):
        cdf = np.zeros((2, 20, 11, 9))
        cdf[0, :, :, 7:] = 1
        cdf[1, :, :, 4:] = 1
        scores, wickets = play(cdf, 3, 10)
        np.testing.assert_equal(scores, [[0, 4]] * 3)
        np.testing.assert_equal(wickets, [[10, 0]] * 3)
        cdf[0, :, :, 1:] = 1
        scores, _ = play(cdf, 3, 10)
        np.testing.assert_equal(scores, [[120, 124]] * 3)

    def test_order_and_cutoff(self):
        f = json.loads(Path("example.json").read_text())
        s = Pool()
        result = forecast(s, f, 200)
        f["teams"].reverse()
        other = forecast(s, f, 200)
        for k, p in other["probs"].items():
            self.assertAlmostEqual(result["probs"][k]+p, 1)
        s.through = f["date"]
        with self.assertRaises(ValueError):
            forecast(s, f, 200)
