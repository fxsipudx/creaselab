import unittest

import numpy as np

from hazard_calibration import adjusted, calibrate, shifted_table, since_wicket
from test_over import delivery
from test_two_over import binary
from two_over_kernel import simulate


class CalibrationTests(unittest.TestCase):
    def test_free_hit_runout_and_conditional_scoring_ratios(self):
        # Free hit removes .3 caught; remaining .1 run-out is doubled.
        events = np.array(
            [
                [0, 0, 0, 0, 0, 0, 1],
                [5, 0, 0, 0, 0, 1, 0],
                [6, 1, 0, 1, 0, 2, 1],
                [6, 1, 0, 2, 0, 0, 1],
            ]
        )
        p = np.array([[0.4, 0, 0, 0, 0, 0.3, 0.3]])
        classes, q, mean = adjusted(
            p, np.array([1]), events, np.array([1, 1, 1 / 3, 2 / 3]), np.log([2])
        )
        np.testing.assert_allclose(q, 0.25)
        np.testing.assert_allclose(mean, 0.5)
        np.testing.assert_allclose(classes[0], [0.5, 0, 0, 0, 0, 0, 0.5])
        self.assertAlmostEqual(classes[0, 0] / (classes[0, 6] - q[0]), 2.0)

    def test_clear_and_recent_offsets_can_oppose(self):
        rows = np.array(
            [
                [0.1, i >= 100, False, i % 100 < (5 if i >= 100 else 15)]
                for i in range(200)
            ]
        )
        global_offset, separate, _, _ = calibrate([rows])
        self.assertAlmostEqual(global_offset[0], 0)
        self.assertGreater(separate[0], 0)
        self.assertLess(separate[1], 0)

    def test_prefix_clock_illegals_and_no_future(self):
        ball = delivery("A", 0)
        wide = dict(ball, extras={"wides": 1})
        wicket = dict(wide, wickets=[dict(kind="run out", player_out="Y")])
        overs = [dict(deliveries=[wicket, wide, ball, ball]), dict(deliveries=[wicket])]
        self.assertEqual(since_wicket(overs, 1), 2)
        self.assertEqual(since_wicket(overs, 2), 0)

    def test_recent_expires_or_resets_at_handoff(self):
        args = binary()
        args[2][:, 1] = -np.inf
        args[2][:, 5] = 0
        args[3][:, :, 1] = -np.inf
        args[3][:, :, 5] = 0
        # Fair dot/wicket outside recent period, 1/4 wicket when recent.
        recent = shifted_table(args[0], -np.log(3))
        u = np.zeros((2, 27))
        u[:, 15] = 0.6
        u[1, 6] = 0.9
        trace = np.empty((2, 3), dtype=np.int64)
        simulate(u, *args, np.zeros((2, 2)), trace, recent, 6)
        np.testing.assert_array_equal(trace, [[6, 0, 1], [5, 1, 1]])
