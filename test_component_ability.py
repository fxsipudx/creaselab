import unittest
from copy import deepcopy

import numpy as np

from component_ability import Components, observation, panel, shrinkage
from test_challenger import delivery, game


class ComponentTest(unittest.TestCase):
    def test_noise_and_repeatable_signal(self):
        # Equal numbers of +1 and -1 observations per cell vs identical
        # observations within a cell with opposite signs across players.
        a = np.array([[10] * 5, [0, 10, 0, 0, 0], [10] * 5])
        b = a.copy()
        b[1] *= -1
        np.testing.assert_equal(shrinkage([a, b]), [4000, 50, 4000, 4000, 4000])
        np.testing.assert_equal(shrinkage([]), np.full(5, 100.0))

    def test_denominators_and_wickets(self):
        n, v = observation(delivery(4, noball=1))
        self.assertEqual(n.sum(), 1)
        self.assertEqual(v[1, 4], 1)
        ball = delivery(4)
        ball["runs"]["non_boundary"] = True
        self.assertEqual(observation(ball)[1][0, 0], 0)
        ball = delivery(0)
        ball["wickets"] = [dict(kind="run out", player_out="A")]
        np.testing.assert_equal(observation(ball)[1][:, 3], [1, 0])

    def test_delayed_release_and_frozen_annual_k(self):
        games = [
            (str(i), game(day))
            for i, day in enumerate(
                ["2017-03-01", "2017-03-02", "2018-03-01", "2018-03-02", "2019-03-01"]
            )
        ]
        games[0][1]["info"]["dates"].append("2017-03-02")
        keys, x, k = panel(games)
        self.assertEqual(keys[1]["through"], "")
        np.testing.assert_array_equal(x[:240, 8:44], 0)
        changed = deepcopy(games)
        changed[2][1]["innings"][0]["overs"][0]["deliveries"][0] = delivery(6)
        _, y, other = panel(changed)
        np.testing.assert_array_equal(x[:360, :-1], y[:360, :-1])
        np.testing.assert_array_equal(k[2018], other[2018])
        self.assertFalse(np.array_equal(x[360, 8:26], y[360, 8:26]))
        self.assertEqual(keys[3]["through"], "2018-03-01")
        _, _, prefix = panel(games[:3])
        np.testing.assert_array_equal(k[2018], prefix[2018])

    def test_identical_pseudo_counts_give_identical_features(self):
        model = Components()
        k = model.strengths()
        _, batch = model.prepare(game("2018-01-01"), k)
        model.release("2018-01-01", batch)
        rows, _ = model.prepare(game("2018-02-01"), k)
        x = np.array(rows)
        np.testing.assert_equal(x[:, :18], x[:, 18:])
        self.assertTrue(np.any(x))
