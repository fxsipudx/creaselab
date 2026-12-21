import unittest

import numpy as np

from deployment_runs import crossfit, scoring_panel, summarize
from test_deployment import innings


class DeploymentRunsTests(unittest.TestCase):
    def test_training_row_cannot_see_own_season_labels(self):
        def replay(bowler, runs):
            matches = [("prior", innings("A")), ("train", innings(bowler))]
            for year, (_, m) in enumerate(matches, 2010):
                m["info"]["dates"] = [f"{year}-05-27"]
            ball = matches[1][1]["innings"][0]["overs"][6]["deliveries"][0]
            ball["runs"] = dict(total=runs, batter=runs)
            predictions = crossfit(matches, {})
            rows = scoring_panel(matches, predictions)
            return predictions["train", 6][1], rows[2011][0]

        x, a = replay("A", 1)
        y, b = replay("G", 6)
        self.assertNotEqual(a.outcome, b.outcome)
        np.testing.assert_array_equal(x, y)
        np.testing.assert_array_equal(a.blocks[0], b.blocks[0])
        np.testing.assert_array_equal(a.blocks[-1][0], b.blocks[-1][0])
        np.testing.assert_allclose(x[2:4], (x[4:6] + x[6:8]) / 2)
        np.testing.assert_allclose(x.sum(axis=1), np.tile([9, 5], (8, 1)))

    def test_uneven_checkpoint_counts_and_paired_years(self):
        errors = np.array([5, 4, 3, 2, 1, 8, 2, 3, 1])
        games = {("ipl", 2018, "a"): [errors] * 3, ("ipl", 2026, "b"): [np.ones(9)]}
        result = summarize(games)
        np.testing.assert_allclose(result["match"]["changes"][0], [-2, -1.5, -1, -0.5])
        np.testing.assert_allclose(
            result["checkpoint"]["changes"][0], [-3, -2.25, -1.5, -0.75]
        )
        self.assertEqual(result["match"]["without2026"], [-4, -3, -2, -1])
        # One match per season leaves no resampling variation.
        self.assertEqual(result["match"]["high"], result["match"]["low"])
        self.assertEqual(result["match"]["changes"][1][-1], -3)
        self.assertEqual(result["match"]["changes"][2][-1], -1)
