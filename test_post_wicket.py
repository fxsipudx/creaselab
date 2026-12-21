import unittest
from collections import Counter
from copy import deepcopy

import numpy as np

from first_par import ParHistory
from over_kernel import event
from post_wicket import Clock, innings_rows, probabilities
from test_first_par import fixture
from test_over import delivery


class PostWicketTests(unittest.TestCase):
    def test_free_hit_excludes_catch_not_wide_runout(self):
        events = np.array(
            [
                [0, 0, 0, 0, 0, 0, 1],
                [5, 0, 0, 0, 0, 1, 0],
                [6, 1, 0, 1, 0, 2, 1],
                [6, 1, 0, 2, 0, 0, 1],
            ]
        )
        p = np.tile([0.4, 0, 0, 0, 0, 0.3, 0.3], (2, 1))
        classes, q, mean = probabilities(
            p, np.array([0, 1]), events, np.array([1, 1, 1 / 3, 2 / 3])
        )
        np.testing.assert_allclose(classes.sum(axis=1), 1)
        np.testing.assert_allclose(q, [0.4, 1 / 7])
        np.testing.assert_allclose(mean, [0.3, 3 / 7])

    def test_non_striker_out_and_illegal_clock(self):
        c = Clock()
        wide = dict(
            delivery("P", 0), extras={"wides": 1}, runs={"total": 1, "batter": 0}
        )
        out = dict(wide, wickets=[dict(kind="run out", player_out="Y")])
        c.observe(out, event(out), 10)
        _, groups = c.before("X", 7, 10, 4, 12)
        self.assertEqual(
            groups, ("1", "survivor", "chase", "same", "high", "immediate")
        )
        c.observe(wide, event(wide), 10)
        _, groups = c.before("Z", 0, 10, 4, 7)
        self.assertEqual(groups, ("1", "incoming", "chase", "same", "low"))
        b = delivery("P", 0)
        for _ in range(12):
            c.observe(b, event(b), 11)
        x, groups = c.before("Z", 6, 12, 4, None)
        self.assertFalse(groups)
        self.assertFalse(x.any())

    def test_final_ball_vacancy_and_future_label_isolation(self):
        m = fixture("2019-01-01")
        overs = m["innings"][0]["overs"]
        overs[5]["deliveries"][-1]["wickets"] = [dict(kind="caught", player_out="X")]
        overs[6]["deliveries"][0]["batter"] = "Z"

        def row(match):
            h = ParHistory([("m", match)])
            h.prepare(match)
            return next(
                innings_rows(
                    "m", match, 1, match["innings"][0], h, Counter({("m", 1, 6, 0): 1})
                )
            )

        a = row(m)
        changed = deepcopy(m)
        balls = changed["innings"][0]["overs"][6]["deliveries"]
        balls[0]["runs"] = dict(total=6, batter=6)
        balls[1]["bowler"] = "D"
        b = row(changed)
        self.assertFalse(a.train)
        self.assertIn("incoming", a.groups)
        self.assertIn("next", a.groups)
        self.assertNotEqual(a.outcome, b.outcome)
        np.testing.assert_array_equal(a.x, b.x)
