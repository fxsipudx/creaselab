import unittest
from copy import deepcopy

import numpy as np

from ability_ablation import controls, diagnostics
from test_challenger import delivery, game


class AblationTest(unittest.TestCase):
    def test_release_and_phase_pooling(self):
        games = [
            (str(i), game(day))
            for i, day in enumerate(["2017-03-01", "2017-03-02", "2017-03-03"])
        ]
        games[0][1]["info"]["dates"].append("2017-03-02")
        changed = deepcopy(games)
        changed[0][1]["innings"][0]["overs"][0]["deliveries"][0] = delivery(6)
        x, y = controls(games), controls(changed)
        np.testing.assert_array_equal(x[:240], y[:240])
        # Changing one powerplay ball affects pooled but not frozen death ratings.
        np.testing.assert_array_equal(x[-1, [1, 4]], y[-1, [1, 4]])
        self.assertTrue(np.all(x[-1, [0, 2, 3, 5]] != y[-1, [0, 2, 3, 5]]))

    def test_sign_and_prior(self):
        m = game("2018-03-01")
        m["innings"][0]["overs"][0]["deliveries"][0] = delivery(6)
        row = controls([("a", m), ("b", game("2018-03-02"))])[120]
        weight = 2 ** (-1 / 365)
        self.assertAlmostEqual(row[1], 5 * weight / (100 + 36 * weight))
        self.assertAlmostEqual(row[2], 5 * weight / (100 + 120 * weight))
        np.testing.assert_allclose(row[:3], -row[3:])

    def test_event_attribution(self):
        p = np.array(
            [
                [0.5, 0.1, 0.1, 0.1, 0.1, 0.1],
                [0.1, 0.2, 0.1, 0.2, 0.2, 0.2],
                [0.2, 0.2, 0.2, 0.2, 0.1, 0.1],
            ]
        )
        parts, binary = diagnostics(p, np.array([0, 1, 3]), np.array([1, 2]))
        np.testing.assert_allclose(parts.sum(axis=1), -np.log([0.5, 0.2]))
        self.assertAlmostEqual(binary[1, 0], -np.log(0.9 * 0.8) / 2)
