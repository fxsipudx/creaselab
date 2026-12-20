import unittest

import numpy as np

from chase import Chase, cell, chase_tables, observations
from simulate import play


class ChaseTests(unittest.TestCase):
    def setUp(self):
        self.match = {
            "info": {"dates": ["2024-04-01"], "overs": 20, "outcome": {}},
            "innings": [{}, {"target": {"overs": 20, "runs": 160},
                             "overs": [{"deliveries": [
                                 {"runs": {"total": 1}, "extras": {"wides": 1}},
                                 {"runs": {"total": 0}, "wickets": [{"kind": "bowled"}]},
                                 {"runs": {"total": 4}},
                             ]}]}],
        }

    def test_pre_ball_state_and_cutoff(self):
        before = list(observations(self.match))
        self.assertEqual(before, [(*cell(0, 160, 0), 8), (*cell(0, 159, 0), 7),
                                  (*cell(1, 159, 1), 4)])
        chase = Chase()
        chase.update(self.match)
        with self.assertRaises(ValueError):
            chase.rates("2024-04-01")
        self.assertEqual(chase.counts.sum(), 3)
        self.match["info"]["outcome"]["method"] = "D/L"
        self.assertFalse(list(observations(self.match)))

    def test_unobserved_cells_preserve_player_distribution(self):
        cdf = np.broadcast_to(np.arange(1, 10)/9, (2, 20, 11, 9))
        rates = Chase().rates("2024-04-01")
        tables = chase_tables(cdf, rates)
        np.testing.assert_allclose(tables[:, :, 3, 4], cdf[1])

    def test_chase_uses_simulated_target(self):
        # High pressure always produces a wicket, low pressure always a single.
        cdf = np.ones((2, 20, 11, 9))
        pressure = np.zeros((20, 11, 4, 5, 9))
        pressure[:, :, :, :, 1:] = 1
        pressure[:, :, :, 4, :7] = 0
        scores, wickets = play(cdf, 2, 7, pressure, np.array([1, 250]))
        np.testing.assert_equal(scores, [[1, 2], [250, 0]])
        np.testing.assert_equal(wickets[:, 1], [0, 10])

    def test_learned_pressure_effect(self):
        chase = Chase()
        chase.counts[5, 1, 4, 6] = 300
        chase.counts[5, 1, 0, 1] = 300
        means, post = chase.rates("2025-01-01")
        self.assertGreater(post[5, 1, 4, 6], means[2, 6])
        self.assertLess(post[5, 1, 0, 6], means[2, 6])
        self.assertTrue(np.all(post > 0))
