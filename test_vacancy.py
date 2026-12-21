import unittest
from collections import Counter

import numpy as np

from distribution_study import DistributionHistory
from post_wicket import innings_rows
from test_first_par import fixture
from vacancy import design, population, summary


class VacancyTests(unittest.TestCase):
    def rows(self, name):
        m = fixture("2019-01-01")
        inn = m["innings"][0]
        inn["overs"][5]["deliveries"][-1]["wickets"] = [
            dict(kind="caught", player_out="X")
        ]
        balls = inn["overs"][6]["deliveries"]
        balls[0].update(batter="Y", non_striker=name)
        balls[1].update(
            batter=name, non_striker="Y", wickets=[dict(kind="caught", player_out=name)]
        )
        balls[2].update(batter="b", non_striker="Y")
        h = DistributionHistory()
        h.vector = lambda role, p, band: np.full(10 if role else 8, ord(p))
        source = innings_rows(
            "m", m, 1, inn, h, Counter(), score_all=True, profiles=True
        )
        return [next(source) for _ in range(3)]

    def test_hidden_entrant_and_later_replacement(self):
        left, right = self.rows("Z"), self.rows("a")
        for arm in "AB":
            np.testing.assert_array_equal(design(left, arm), design(right, arm))
        for arm in "CD":
            a, b = design(left, arm), design(right, arm)
            np.testing.assert_array_equal(a[0], b[0])
            self.assertFalse(np.array_equal(a[1], b[1]))
        np.testing.assert_array_equal(design(left, "C")[2, 7:15], np.zeros(8))
        np.testing.assert_array_equal(design(left, "D")[2, 7:15], np.full(8, ord("b")))

    def test_weighting_changes_estimand_not_clusters(self):
        games = {}
        for mid, n, d in [(1, 1, 2.0), (2, 9, -1.0)]:
            scores = np.zeros((4, 7))
            scores[3, 0] = d * n
            games["ipl", 2018, mid] = (n, scores)
        result = summary(games)
        self.assertAlmostEqual(result["match"]["delta"][0][0], 0.5)
        self.assertAlmostEqual(result["exposure"]["delta"][0][0], -0.7)

    def test_overlap_counted_once_before_exposure_weighting(self):
        rows = self.rows("Z")
        rows[0].weight = 1
        rows[1].weight = 2
        result = population(rows)
        self.assertEqual(result["counts"], [3, 2, 3])
        np.testing.assert_allclose(result["rates"], [1 / 3, 1 / 2, 2 / 3])
