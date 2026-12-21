import unittest
from unittest.mock import patch

import numpy as np

from pace_study import panel, progression
from test_profiles import match


class PaceTest(unittest.TestCase):
    @patch("delivery_data.Matchups")
    def test_current_tracking_cannot_change_features_or_eligibility(self, matchups):
        matchups.return_value.factor.return_value = np.ones(9)
        games = [(str(y), match([f"{y}-01-01"])) for y in range(2012, 2015)]
        early = [(2012, 1, 0, "b1", "a1", True, 4)] * 30
        late = [(2013, 1, 0, "b1", "a1", False, 0)] * 60
        rows, before = panel(games, {2012: early})
        _, after = panel(games, {2012: early, 2013: late})
        self.assertEqual([r["id"] for r in rows], ["2013", "2014"])
        np.testing.assert_array_equal(before[0], after[0])
        self.assertGreater(before[1, 4], after[1, 4])
        rows, _ = panel(games, {2012: early[:-1], 2013: late})
        self.assertEqual([r["id"] for r in rows], ["2014"])

    def test_balls_faced_excludes_current_attempt_and_wides(self):
        game = match(["2017-01-01"])
        deliveries = game["innings"][0]["overs"][0]["deliveries"]
        ball = deliveries[0]
        deliveries[:] = [
            dict(ball, extras={"wides": 1}),
            dict(ball, extras={"noballs": 1}),
            ball,
        ]
        self.assertEqual([r[-1] for r in progression([("m", game)])], [0, 0, 1])
