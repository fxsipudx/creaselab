import unittest

import numpy as np

from wicket_feedback import adjustments


class FeedbackTest(unittest.TestCase):
    def setUp(self):
        self.p = np.zeros((20, 10, 2, 2))
        self.p[:, :, 1, 0] = 1
        self.v = np.zeros((121, 11))
        self.v[:, :10] = np.arange(121)[:, None]
        self.effects = np.zeros((3, 2))

    def test_last_ball_has_no_future_cost(self):
        self.effects[2] = [0.5, 1]
        self.assertEqual(
            adjustments(self.v, self.p, 119, 9, self.effects), (0.5, 0.5, 0)
        )
        self.assertEqual(adjustments(self.v, self.p, 119, 10, self.effects), (0, 0, 0))

    def test_last_wicket_stops_later_run_lift(self):
        self.effects[2] = [1, 1]
        # Two balls, each worth 1.5 after adjustment. Only half reach ball two.
        c, f, _ = adjustments(self.v, self.p, 118, 9, self.effects)
        self.assertAlmostEqual(c, 1)
        self.assertAlmostEqual(f, 1.5 * 1.5 - 2)

    def test_illegal_wicket_before_legal_ball(self):
        self.p[:] = [[0.1, 0.1], [0.8, 0]]
        self.effects[2] = [2, 0]
        c, f, _ = adjustments(self.v, self.p, 119, 9, self.effects)
        self.assertAlmostEqual(c, 2 * 0.8 / 0.9)
        self.assertEqual(c, f)

    def test_phase_boundary_and_bounded_hazard(self):
        self.effects[1] = [0, 2]
        # Only the final middle-over ball remains before the last 30 balls.
        c, f, clipped = adjustments(self.v, self.p, 89, 9, self.effects)
        self.assertEqual((c, f, clipped), (0, -30, 1))
        with self.assertRaises(ValueError):
            adjustments(self.v, self.p, 90, 9, self.effects)
