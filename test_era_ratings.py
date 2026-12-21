import unittest
from copy import deepcopy
from datetime import date

import numpy as np

import cricket
from era_ratings import decay_context, panel
from test_challenger import delivery, game


class EraRatingsTest(unittest.TestCase):
    def test_context_clock_only(self):
        ratings = cricket.Ratings()
        ratings.through = "2021-01-01"
        ratings.context[0][:] = (20, 10)
        ratings.context[0, "ground"][:] = (6, 4)
        decay_context(ratings, "2023-01-01")
        np.testing.assert_allclose(ratings.context[0], [10, 5])
        np.testing.assert_allclose(ratings.context[0, "ground"], [3, 2])
        with self.assertRaises(ValueError):
            decay_context(ratings, "2020-01-01")

    def test_overnight_and_doubleheader(self):
        games = [
            (str(i), game(day))
            for i, day in enumerate(
                ["2018-01-01", "2018-01-02", "2018-01-02", "2020-01-01", "2021-01-01"]
            )
        ]
        games[0][1]["info"]["dates"].append("2018-01-02")
        games[0][1]["innings"][0]["overs"][0]["deliveries"][0] = delivery(6)
        keys, data, _ = panel(games)
        self.assertEqual([k[3] for k in keys[:3]], ["", "", ""])
        start = sum(k[2] for k in keys[:4])
        state, _ = cricket.replay(games[:4])
        day = date(2021, 1, 1).toordinal()
        for role, player in enumerate(("A", "C")):
            count, value = state.stats(player, day)[role, 0, :2]
            self.assertAlmostEqual(data[start, 5 + role], value / (100 + count))
        self.assertFalse(np.allclose(data[start, 5:7], data[start, 7:9]))
        changed = deepcopy(games)
        changed[-1][1]["innings"][0]["overs"][0]["deliveries"][0] = delivery(4)
        _, after, _ = panel(changed)
        np.testing.assert_array_equal(data[:, :-1], after[:, :-1])
        self.assertNotEqual(data[start, -1], after[start, -1])
