import unittest

import numpy as np

from contribution import legal_variance
from dispersion_study import atoms, replay, score


class DispersionTest(unittest.TestCase):
    def test_wides_have_geometric_variance(self):
        # One run per wide, then a dot. The number of wides is geometric.
        p = np.array([[0.8, 0.2]])
        np.testing.assert_allclose(
            legal_variance(p, np.array([[0, 1, 0, 0], [1, 0, 1, 0]])), 0.2 / 0.8**2
        )

    def test_style_same_mean_different_variance(self):
        moments = np.array([[0, 1, 0, 0], [1, 1, 1, 1], [6, 1, 36, 6]])
        p = np.array([[5 / 6, 0, 1 / 6], [0, 1, 0]])
        np.testing.assert_allclose(legal_variance(p, moments), [5, 0])

    def test_crps_and_fixed_mean_with_clipping(self):
        x = atoms([-100, 0, 2, 3, 4], 2, 30)
        self.assertEqual(x.min(), 0)
        self.assertAlmostEqual(x.mean(), 2)
        expected = np.mean(abs(x - 3)) - 0.5 * np.mean(abs(x[:, None] - x))
        self.assertAlmostEqual(score(x, 3)["crps"], expected)
        self.assertEqual(score(np.array([3.0]), 7)["crps"], 4)

    def test_same_year_outcomes_do_not_change_forecast(self):
        rows = [
            dict(
                id=str(i),
                year=year,
                at=60,
                par=170,
                score=70,
                lost=3,
                base=[80, 3],
                actual=[runs, 2],
                effects=[[0, 0], [0, 0]],
                variance_excess=[i, 1],
            )
            for i, (year, runs) in enumerate(
                [(2018, 60), (2018, 90), (2019, 75), (2019, 80)]
            )
        ]
        before = list(replay(rows))
        rows[2]["actual"][0] = 200
        after = list(replay(rows))
        self.assertEqual(before[1], after[1])
        for name in ("state", "player"):
            self.assertEqual(before[0][name]["intervals"], after[0][name]["intervals"])
